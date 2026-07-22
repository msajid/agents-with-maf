"""
Demo 4 (CLI) -- drive the handoff workflow from a terminal.

Handoff is interactive: whenever an agent doesn't call the handoff tool, the
workflow pauses with a `request_info` event containing a
`HandoffAgentUserRequest` -- it needs a human to say something before it can
continue. Separately, whenever `booking_agent` wants to call the
approval-gated `book_appointment` tool, a *different* kind of `request_info`
event shows up: a `Content` of type `"function_approval_request"`. Both are
handled in the same loop below, distinguished only by the type of
`event.data`.

Usage:
    python cli.py
"""

import asyncio

from agent_framework import Content
from agent_framework.orchestrations import HandoffAgentUserRequest

from workflow import build_handoff_workflow


def responding_agent(output) -> str | None:
    """Name of the agent that produced this output (AgentResponse), if known."""
    for message in reversed(getattr(output, "messages", None) or []):
        if getattr(message, "author_name", None):
            return message.author_name

    return getattr(output, "agent_id", None)


def print_outputs(result) -> None:
    for output in result.get_outputs():
        text = getattr(output, "text", None)
        if text:
            name = responding_agent(output)
            prefix = f"[{name}] " if name else ""
            print(f"\n{prefix}{text}")


async def main() -> None:
    workflow = build_handoff_workflow()

    print("Dental Clinic (Handoff). Type 'exit' to quit.")
    print("Try: 'What are your opening hours?'")
    print("Then: 'Book me a cleaning appointment' -- booking will ask for your patient id (try P1001 or P1002)\n")

    user_input = input("You: ").strip()
    result = await workflow.run(user_input)

    while True:
        print_outputs(result)
        pending = result.get_request_info_events()
        if not pending:
            print("\n(workflow reached a terminal state)")
            break

        responses: dict = {}
        exiting = False

        for request in pending:
            if isinstance(request.data, HandoffAgentUserRequest):
                answer = input("\nYou: ").strip()
                if answer.lower() in {"exit", "quit"}:
                    exiting = True
                    break
                responses[request.request_id] = HandoffAgentUserRequest.create_response(answer)

            elif isinstance(request.data, Content) and request.data.type == "function_approval_request":
                call = request.data.function_call
                print(f"\n--- Approval required: {call.name}({call.parse_arguments()}) ---")
                approved = input("Approve? (y/n): ").strip().lower() == "y"
                responses[request.request_id] = request.data.to_function_approval_response(approved=approved)

        if exiting:
            break

        result = await workflow.run(responses=responses)


if __name__ == "__main__":
    asyncio.run(main())
