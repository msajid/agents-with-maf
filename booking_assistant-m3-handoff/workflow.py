"""
Handoff: a triage agent routes to inquiry or booking specialists

Docs: https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/handoff

Three agents, connected in a full mesh via `HandoffBuilder` (no explicit
`add_handoff(...)` calls below, so every agent can hand off directly to
every other agent):

    triage_agent  <-->  inquiry_agent
         <-->              <-->
         `-------->  booking_agent

`triage_agent` sees the very first user message and decides -- by calling a
handoff tool that the orchestration injects automatically -- whether to
answer itself or hand the conversation off to a specialist. Every message
after that goes directly to whichever agent is currently active (the
orchestration does not route back through triage_agent between turns), so
each specialist's own instructions must cover when to hand off, not just
triage_agent's:

- `inquiry_agent` hands off directly to `booking_agent` for anything
  patient- or appointment-specific (booking, or looking up an existing
  appointment) -- it has no patient data to answer those itself.
- `booking_agent` hands off directly to `inquiry_agent` for general clinic
  questions unrelated to the current patient's own booking, and back to
  `triage_agent` for anything else (e.g. the patient changes topic
  entirely).

Only `booking_agent` needs a patient id, since booking and appointment
lookups are patient-specific. It owns the `identify_patient` tool: the first
time a patient reaches booking, the agent asks for and verifies their id,
which loads the patient's saved session (profile.json, session.json,
appointments) into a `PatientSession` object shared by every agent in the
mesh. Once identified, the session stays available across handoffs -- if the
patient bounces to inquiry and back to booking, booking_agent does not ask
again.

Context providers do the per-agent grounding:

- `inquiry_agent` gets `ClinicInfoProvider`: clinic policies and per-branch
  opening hours from data/clinic/clinic_info.json.
- `booking_agent` gets `PatientProfileProvider` (profile, preferences, booked
  appointments; saves the session back after each turn) and
  `UserMemoryProvider` (durable facts remembered across conversations).

This defines the workflow and serves it through DevUI. For the raw
request/response loop spelled out in a terminal (useful if you want to see
exactly what's happening without the UI), see `cli.py`.

Usage:
    python workflow.py
"""

from agent_framework import FileCheckpointStorage
from agent_framework.devui import serve
from agent_framework.foundry import FoundryChatClient
from agent_framework.observability import create_resource, enable_instrumentation
from agent_framework.orchestrations import HandoffAgentUserRequest, HandoffBuilder
from azure.identity import AzureCliCredential
from azure.monitor.opentelemetry import configure_azure_monitor

from context_providers.clinic_info import ClinicInfoProvider
from context_providers.patient_profile import PatientProfileProvider
from context_providers.user_memory import UserMemoryProvider
from llm_config import LLMProviderConfig
from patient_session import (
    PatientSession,
    make_get_appointment_details,
    make_identify_patient,
    make_list_appointments,
)
from tools import book_appointment, get_all_dentists, get_free_slots

llmconfig = LLMProviderConfig()

# Same Application Insights wiring as booking_assistant-m3 / booking_assistant-m3-hitl.
# Module-level so every entrypoint that builds on this file -- workflow.py (DevUI),
# cli.py, and foundry_host.py (Foundry hosted agent) -- gets tracing for all three
# agents in the mesh without configuring it separately. When hosted, the platform
# injects APPLICATIONINSIGHTS_CONNECTION_STRING itself, so no code changes are needed
# between local and hosted runs -- the same connection string just comes from a
# different place.
if llmconfig.application_insights_connection_string:
    configure_azure_monitor(
        connection_string=llmconfig.application_insights_connection_string,
        resource=create_resource(),
        enable_live_metrics=True,
    )

    enable_instrumentation(enable_sensitive_data=True)


def build_handoff_workflow():
    """Build a fresh set of agents and a fresh handoff workflow (state isolation)."""

    # One shared session object per workflow: identify_patient fills it in at
    # booking, and every agent's context providers/instructions read it after handoff.
    patient_session = PatientSession()

    chat_client = FoundryChatClient(
        project_endpoint=llmconfig.foundry_project_endpoint,
        model=llmconfig.foundry_model,
        credential=AzureCliCredential(),
    )

    triage_agent = chat_client.as_agent(
        instructions=(
            "You are frontline triage for a Dental Clinic. Route every message immediately, without "
            "asking for a patient id yourself: hand off to the booking specialist for checking slots, "
            "existing appointments, or booking an appointment. Hand off to the inquiry specialist for "
            "general questions about the clinic (branches, opening hours, policies, dentist listings "
            "and specialties) -- these do not require a patient id. Only handle simple greetings "
            "yourself."
        ),
        description="Routes patients to the right specialist.",
        name="triage_agent",
        # Overrides the client's default model for this agent only: triage just classifies
        # intent and calls a handoff tool, so a faster non-reasoning model is a better fit
        # than the reasoning model the specialists use.
        default_options={"model": llmconfig.foundry_triage_model},
        # Required by HandoffBuilder: keeps each agent's local history consistent
        # with the service across handoff tool-call short-circuits.
        require_per_service_call_history_persistence=True,
    )

    inquiry_agent = chat_client.as_agent(
        instructions=(
            "You answer general questions about Dental Clinic. Clinic policies and "
            "per-branch opening hours are provided in your context; use get_all_dentists for "
            "dentist listings and specialties. You have no access to any patient-specific data -- "
            "you cannot book appointments, and you cannot look up a patient's existing appointments "
            "or their details. Hand off directly to booking_agent for any of that, including a "
            "patient asking about an appointment they already have (e.g. \"what are my appointments\" "
            "or \"tell me about appointment A-XXXXXXXX\"), even if no other booking action is involved."
        ),
        description="Answers general clinic questions (policies, opening hours, dentists).",
        name="inquiry_agent",
        tools=[get_all_dentists],
        context_providers=[ClinicInfoProvider()],
        require_per_service_call_history_persistence=True,
    )

    booking_agent = chat_client.as_agent(
        instructions=(
            "You help patients find and book dental appointments. Booking and appointment lookups "
            "are patient-specific, so before doing anything else you need a verified patient id.\n"
            "If your context says no patient has been identified yet, ask the patient for their "
            "patient id and verify it with identify_patient before proceeding. If verification "
            "fails, say so and ask them to re-check the id.\n"
            "Once identified, the current patient's id, profile preferences, booked appointments, "
            "and remembered facts are provided in your context -- never ask for the patient id "
            "again, and always pass it as the patient_id argument to book_appointment. When "
            "searching slots, apply known preferences (branch, dentist gender, time of day) from "
            "context as default arguments to get_free_slots automatically -- do not ask the patient "
            "to restate preferences you already know; only ask for what's still missing. Use "
            "get_free_slots before offering times -- only mention slots it returns. Only call "
            "book_appointment after the patient has picked a specific slot_id and given a visit "
            "reason. Use list_appointments when the patient asks what they have booked -- it "
            "reflects any appointment just booked this turn, unlike the profile context, which is "
            "only as current as the start of the turn. Use get_appointment_details when the "
            "patient asks about a specific booked appointment (e.g. the dentist's specialty).\n"
            "Hand off directly to inquiry_agent for general clinic questions unrelated to this "
            "patient's own booking (branches, opening hours, policies, dentist listings). Hand back "
            "to triage_agent for anything else outside booking."
        ),
        description="Finds slots and books appointments for the identified patient.",
        name="booking_agent",
        tools=[
            make_identify_patient(patient_session),
            get_free_slots,
            book_appointment,
            make_list_appointments(patient_session),
            make_get_appointment_details(patient_session),
        ],
        context_providers=[
            PatientProfileProvider(patient_session),
            UserMemoryProvider(patient_session),
        ],
        require_per_service_call_history_persistence=True,
    )

    from agent_framework import FileCheckpointStorage

    storage = FileCheckpointStorage(storage_path="./checkpoints")

    return (
        HandoffBuilder(
            name="clinic_triage_handoff",
            participants=[triage_agent, inquiry_agent, booking_agent],
            checkpoint_storage=storage
        )
        .with_start_agent(triage_agent)
        .build()
    )


class _DevUIHandoffWorkflow:
    """Wraps a handoff `Workflow` so DevUI's plain-string HIL replies work.

    When an agent doesn't hand off, `HandoffAgentExecutor` pauses with
    `ctx.request_info(HandoffAgentUserRequest(...), list[Message])` -- it
    needs the user's next message before it can continue. `cli.py` answers
    this correctly because it wraps the reply itself with
    `HandoffAgentUserRequest.create_response(answer)` before calling
    `workflow.run(responses=...)`. DevUI's generic HIL UI doesn't know that;
    it submits the raw string the user typed. The framework's own response
    coercion (`try_coerce_to_type`) only handles int->float and
    dict->dataclass/pydantic, not str->list[Message], so DevUI replies fail
    with "Response type mismatch ... expected list[Message], got str"
    instead of resuming. This wraps plain-string responses the same way
    `cli.py` does, right before delegating to the real `Workflow.run`, so
    only the same request kind `cli.py` already forwards correctly reaches
    it -- approval responses (dicts/bools) pass through untouched.

    Duck-typed (not a `Workflow` subclass) because DevUI's entity discovery
    only checks for a `.executors` attribute, and `__getattr__` below
    forwards everything else straight through to the wrapped workflow.
    """

    def __init__(self, workflow) -> None:
        self._workflow = workflow

    def __getattr__(self, name):
        return getattr(self._workflow, name)

    def run(self, message=None, **kwargs):
        responses = kwargs.get("responses")
        if responses:
            kwargs["responses"] = {
                request_id: (
                    HandoffAgentUserRequest.create_response(response)
                    if isinstance(response, str)
                    else response
                )
                for request_id, response in responses.items()
            }
        return self._workflow.run(message, **kwargs)


workflow = _DevUIHandoffWorkflow(build_handoff_workflow())


if __name__ == "__main__":
    serve(entities=[workflow], auto_open=True, auth_enabled=False)
