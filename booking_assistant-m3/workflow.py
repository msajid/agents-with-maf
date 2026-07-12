"""
Dentist Booking Assistant Workflow

Wraps the booking agent as the single executor in a Microsoft Agent
Framework workflow, then serves it through DevUI for interactive testing.

The workflow's start executor accepts a structured ``PatientChatRequest``
(patient_id + message) so the correct patient session -- and therefore the
correct ``patient_id`` in session state that booking tools rely on -- is
loaded before the agent runs.

Usage:
    python workflow.py
"""

from dataclasses import dataclass
from typing import Never

from agent_framework import (
    AgentResponse,
    AgentResponseUpdate,
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)
from agent_framework.devui import serve

from agent import create_booking_agent, load_or_create_patient_session, save_patient_session


@dataclass
class PatientChatRequest:
    """Structured input for the booking workflow: who is asking, and what they said."""

    patient_id: str
    message: str


class BookingAgentExecutor(Executor):
    """Runs the booking agent against a per-request patient session.

    Unlike the framework's default AgentExecutor (which binds a single session
    at construction time), this executor loads the session for the
    ``patient_id`` given in each request, so ``session.state["patient_id"]``
    -- which booking tools and PatientIdProvider depend on -- is always
    correct for the caller.
    """

    def __init__(self, agent, id: str = "booking-assistant") -> None:
        super().__init__(id)
        self._agent = agent

    @handler
    async def handle_chat(
        self,
        request: PatientChatRequest,
        ctx: WorkflowContext[Never, str | AgentResponseUpdate],
    ) -> None:
        if not request.patient_id:
            await ctx.yield_output("A patient_id is required.")
            return

        try:
            session = load_or_create_patient_session(self._agent, request.patient_id)
        except ValueError as exc:
            await ctx.yield_output(str(exc))
            return

        if ctx.is_streaming():
            updates: list[AgentResponseUpdate] = []
            async for update in self._agent.run(request.message, stream=True, session=session):
                updates.append(update)
                await ctx.yield_output(update)
            response = AgentResponse.from_updates(updates)
        else:
            response = await self._agent.run(request.message, session=session)
            await ctx.yield_output(response.text)

        save_patient_session(request.patient_id, session)


booking_agent = create_booking_agent()
booking_executor = BookingAgentExecutor(booking_agent)

workflow = (
    WorkflowBuilder(
        name="Dentist Booking Workflow",
        description="Single-agent workflow that finds dentists and books appointments.",
        start_executor=booking_executor,
    )
    .build()
)


if __name__ == "__main__":
    serve(entities=[workflow], auto_open=True)
