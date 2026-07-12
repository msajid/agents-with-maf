"""
Human-in-the-Loop: approve a booking before it happens

The booking agent's `book_appointment` tool is marked
`approval_mode="always_require"` (see tools.py). When the agent decides to
call it, the Agent Framework runtime pauses BEFORE the tool executes: the
agent's response carries a `Content` of type "function_approval_request"
(surfaced via `response.user_input_requests`) instead of a tool result.

Usage:
    python workflow.py
"""

from dataclasses import dataclass
from typing import Literal, Never

from agent_framework import (
    AgentResponse,
    AgentSession,
    Content,
    Executor,
    Message,
    WorkflowBuilder,
    WorkflowContext,
    handler,
    response_handler,
)
from agent_framework.devui import serve

from agent import create_booking_agent, load_or_create_patient_session, save_patient_session


@dataclass
class PatientChatRequest:
    """Structured input for the booking workflow: who is asking, and what they said."""

    patient_id: str
    message: str


@dataclass
class ApprovalDecision:
    """What the human sends back: approve or reject, plus optional notes for the clinic."""

    decision: Literal["approve", "reject"]
    notes: str = ""


@dataclass
class ApprovalPrompt:
    """What we hand to the human: the pending tool call, plus everything needed
    to resume the same agent turn once they answer."""

    patient_id: str
    message: str
    session: AgentSession
    request: Content  # a "function_approval_request" Content


class BookingAgentExecutor(Executor):
    """Runs the booking agent against a per-request patient session, and bridges
    any approval-required tool call out to a human via request_info events."""

    def __init__(self, agent, id: str = "booking-assistant") -> None:
        super().__init__(id)
        self._agent = agent

    @handler
    async def handle_chat(
        self,
        request: PatientChatRequest,
        ctx: WorkflowContext[Never, str],
    ) -> None:
        if not request.patient_id:
            await ctx.yield_output("A patient_id is required.")
            return

        try:
            session = load_or_create_patient_session(self._agent, request.patient_id)
        except ValueError as exc:
            await ctx.yield_output(str(exc))
            return

        response = await self._agent.run(request.message, session=session)
        await self._resolve(request.patient_id, session, response, ctx)

    @response_handler
    async def on_approval(
        self,
        original_request: ApprovalPrompt,
        response: ApprovalDecision,
        ctx: WorkflowContext[Never, str],
    ) -> None:
        approved = response.decision == "approve"
        approval_response = original_request.request.to_function_approval_response(approved=approved)

        # Keep the approval response in its own message: the underlying chat client
        # maps a function_approval_response content to a provider-specific "tool output"
        # item, and mixing it with a plain text content in the same message produces an
        # item with an invalid role for that item type. Notes go in a separate message.
        follow_up: list[Message] = [Message("user", [approval_response])]
        if response.notes.strip():
            follow_up.append(
                Message("user", [Content.from_text(f"Human reviewer notes for the clinic: {response.notes.strip()}")])
            )

        agent_response = await self._agent.run(follow_up, session=original_request.session)
        await self._resolve(original_request.patient_id, original_request.session, agent_response, ctx)

    async def _resolve(
        self,
        patient_id: str,
        session: AgentSession,
        response: AgentResponse,
        ctx: WorkflowContext[Never, str],
    ) -> None:
        """Either surface a pending approval, or finish the turn."""
        pending = response.user_input_requests
        if not pending:
            save_patient_session(patient_id, session)
            await ctx.yield_output(response.text)
            return

        # This demo has exactly one approval-gated tool (book_appointment), so a
        # single turn will only ever produce one pending approval at a time.
        await ctx.request_info(
            request_data=ApprovalPrompt(patient_id=patient_id, message="Approve or Reject", session=session, request=pending[0]),
            response_type=ApprovalDecision,
        )


booking_agent = create_booking_agent()
booking_executor = BookingAgentExecutor(booking_agent)

workflow = (
    WorkflowBuilder(
        name="Dentist Booking Workflow (HITL)",
        description="Single-agent workflow where booking a slot requires human approval.",
        start_executor=booking_executor,
    )
    .build()
)


if __name__ == "__main__":
    serve(entities=[workflow], auto_open=True)
