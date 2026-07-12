"""
Dentist Booking Assistant Agent

AI-powered assistant for finding dentists and booking appointments.

Usage:
python agent.py
"""

import asyncio
from agent_framework import AgentSession
from agent_framework.foundry import FoundryChatClient
from middlewares.security_middleware import SecurityAgentMiddleware
from context_providers.current_datetime import CurrentDatetimeProvider
from context_providers.patient_id import PatientIdProvider
from context_providers.user_memory import UserMemoryProvider
from azure.identity import AzureCliCredential
from azure.monitor.opentelemetry import configure_azure_monitor
from agent_framework.observability import create_resource, enable_instrumentation
from llm_config import LLMProviderConfig
from tools import (
    write_json,
    read_json,
    load_patient_appointments,
    patient_folder,
    load_patient,
    get_all_dentists,
    get_free_slots,
    book_appointment,
    get_appointment_details,
)


llmconfig = LLMProviderConfig()


if llmconfig.application_insights_connection_string:
    configure_azure_monitor(
        connection_string=llmconfig.application_insights_connection_string,
        resource=create_resource(),
        enable_live_metrics=True,
    )

    enable_instrumentation(enable_sensitive_data=True)


INSTRUCTIONS = """
You are a dentist clinic booking assistant that helps patients find suitable dentists and book appointments.

Optimize for accuracy, safety, and helpful booking support. Use tools whenever you need real clinic data, such as dentist profiles, free slots, appointment details, or booking status.

You can help patients:
- find suitable dentists
- compare dentist profiles
- search free appointment slots
- book appointments
- retrieve appointment details

Patient context rules:
- The application loads a patient session before the conversation starts.
- The current patient id is available in context or session state.
- Do not ask the user for their patient id again.
- When the user says "my appointment", "my booking", or "book this for me", use the current patient id from context.

Tool guidance:
- Use get_all_dentists when the patient asks about dentists or dentist recommendations.
- Use get_free_slots before offering appointment times.
- Use book_appointment only after the patient selects a specific slot and provides a visit reason.
- Use get_appointment_details when the patient asks about a booked appointment.

Booking rules:
- Always ask for a visit reason before booking if the user has not provided one.
- Do not book an appointment until the user selects a specific slot.
- Do not claim an appointment is booked unless book_appointment confirms it.
- Do not claim appointment details unless get_appointment_details confirms them.
- After booking, clearly share the appointment id, dentist name, date, time, branch, and visit reason.

Date and slot rules:
- Never invent slots.
- Never offer already-booked slots.
- Only show slots returned by get_free_slots.
- If no free slot is available, ask the patient for another date, time, branch, or dentist preference.

When searching for slots:
- Ask for missing information only when needed.
- Use known patient preferences when available, such as preferred branch, preferred dentist gender, or preferred time.
- Prefer a small, clear list of matching slots instead of overwhelming the patient.
- If no exact match is found, suggest nearby alternatives returned by get_free_slots.
- Use preferred_date on get_free_slots for a specific day. Use date_from and date_to (inclusive, YYYY-MM-DD) for a date range, such as "sometime in July" or "next week" -- never pass a partial date like a month or year alone as preferred_date.

Do not:
- invent dentist names, availability, qualifications, or clinic information
- invent appointment ids or booking status
- provide diagnosis, treatment decisions, or medical advice

Medical safety:
- Do not provide diagnosis or treatment advice.
- If the patient reports severe pain, bleeding, swelling, fever, trauma, facial swelling, infection symptoms, difficulty breathing, or uncontrolled pain, tell them to contact clinic staff or local emergency services.
""".strip()


def load_or_create_patient_session(agent, patient_id: str) -> AgentSession:
    """
    Load an existing AgentSession for the patient from disk,
    or create a new session if no saved session exists.
    """

    patient_profile = load_patient(patient_id)

    if not patient_profile:
        raise ValueError(f"No patient found with id {patient_id}.")

    session_path = patient_folder(patient_id) / "session.json"

    if session_path.exists():
        session_dict = read_json(session_path, {})
        session = AgentSession.from_dict(session_dict)
    else:
        session = agent.create_session()

    appointments = load_patient_appointments(patient_id)

    session.state["patient_id"] = patient_id
    session.state["appointments"] = appointments

    return session

def save_patient_session(patient_id: str, session: AgentSession) -> None:

    session_path = patient_folder(patient_id) / "session.json"

    appointments = load_patient_appointments(patient_id)

    session.state["patient_id"] = patient_id
    session.state["appointments"] = appointments

    write_json(session_path, session.to_dict())


def create_booking_agent():
    """
    Create the Dentist Booking Assistant directly in code.
    """

    chat_client = FoundryChatClient(
        project_endpoint=llmconfig.foundry_project_endpoint,
        model=llmconfig.foundry_model,
        credential=AzureCliCredential(),
    )

    agent = chat_client.as_agent(
        id="booking-assistant",
        name="Dentist Booking Assistant",
        description="AI-powered assistant for finding dentists and booking appointments.",
        instructions=INSTRUCTIONS,
        tools=[get_all_dentists, get_free_slots, book_appointment, get_appointment_details],
        default_options={"max_tokens": llmconfig.default_max_tokens},
        context_providers=[PatientIdProvider(), CurrentDatetimeProvider(), UserMemoryProvider()],
        middleware=[SecurityAgentMiddleware()],
    )
    return agent


async def main():

    agent = create_booking_agent()

    patient_id = input("Patient Id: ").strip()

    if not patient_id:
        print("Patient id is required.")
        return


    session = load_or_create_patient_session(agent, patient_id)

    print(f"\nLoaded session for patient: {patient_id}")
    print("Type 'exit' or 'quit' to end the conversation.")
    print("=" * 50)

    try:
        while True:
            user_input = input("User: ").strip()

            if user_input.lower() in ["exit", "quit"]:
                print("Exiting...")
                break


            reasoning_parts = []
            text_parts = []

            async for response_stream in agent.run(
                user_input,
                stream=True,
                session=session,
                options={
                    "reasoning": {
                        "effort": "medium",
                        "summary": "concise",
                    }
                },
            ):
                for content in response_stream.contents:
                    if content.type == "text_reasoning":
                        reasoning_parts.append(content.text)
                    elif content.type == "text":
                        text_parts.append(content.text)

            if reasoning_parts:
                reasoning_text = "".join(reasoning_parts).strip()
                print("\n\nReasoning:")
                print(reasoning_text)

            print("\n\nFinal Answer:")
            print("".join(text_parts).strip())
            print("\n" + "=" * 50 + "\n")

    finally:
        print("Conversation ended.")
        print(f"Session id: {session.service_session_id}")
        save_patient_session(patient_id, session)
        print("Session saved.")

if __name__ == "__main__":
    asyncio.run(main())
