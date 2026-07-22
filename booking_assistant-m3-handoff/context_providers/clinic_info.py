from typing import Any

from agent_framework import AgentSession, ContextProvider, SessionContext

from tools import CLINIC_DIR, read_json

CLINIC_INFO_FILE = CLINIC_DIR / "clinic_info.json"


class ClinicInfoProvider(ContextProvider):
    """Injects clinic policies and per-branch opening hours into the agent's context.
    """

    def __init__(self) -> None:
        super().__init__("clinic-info")

    async def before_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        info = read_json(CLINIC_INFO_FILE, {})

        if not info:
            return

        lines = [f"Clinic information for {info.get('clinic_name', 'the clinic')}:"]

        branches = info.get("branches", [])
        if branches:
            lines.append("\nBranches and opening hours:")
            for branch in branches:
                lines.append(f"- {branch['name']} (phone: {branch.get('phone', 'n/a')})")
                for days, hours in branch.get("opening_hours", {}).items():
                    lines.append(f"    {days}: {hours}")

        policies = info.get("policies", [])
        if policies:
            lines.append("\nClinic policies:")
            for policy in policies:
                lines.append(f"- {policy['topic']}: {policy['policy']}")

        lines.append(
            "\nAnswer policy and opening-hours questions strictly from the information above; "
            "do not invent branches, hours, fees, or policies."
        )

        context.extend_instructions(self.source_id, "\n".join(lines))
        print(f"[ClinicInfoProvider] Injected {len(branches)} branches and {len(policies)} policies.")

    async def after_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        pass
