from typing import Any

from agent_framework import AgentSession, ContextProvider, SessionContext

from patient_session import PatientSession, save_patient_session


class PatientProfileProvider(ContextProvider):
    """Injects the identified patient's profile and appointments into the booking agent.
    """

    def __init__(self, patient_session: PatientSession) -> None:
        super().__init__("patient-profile")
        self._patient_session = patient_session

    async def before_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        patient = self._patient_session

        if not patient.identified:
            context.extend_instructions(
                self.source_id,
                "No patient has been identified yet. Do not search slots or book anything until "
                "you have asked for the patient id and verified it with identify_patient.",
            )
            return

        profile = patient.profile
        lines = [
            f"Current patient id: {patient.patient_id}. Never ask the patient for it, and always "
            "pass it as the patient_id argument to book_appointment.",
            f"Patient name: {profile.get('name', 'unknown')}.",
        ]

        preferences = {
            "preferred branch": profile.get("preferred_branch"),
            "preferred dentist gender": profile.get("preferred_dentist_gender"),
            "preferred time of day": profile.get("preferred_time"),
        }
        known_preferences = [f"{label}: {value}" for label, value in preferences.items() if value]
        if known_preferences:
            lines.append(
                "Known profile preferences: " + "; ".join(known_preferences) + ". "
                "Apply these automatically as default arguments to get_free_slots -- do not ask "
                "the patient to restate them. Only skip a preference if the patient says something "
                "that contradicts it (e.g. asks for a different time or branch) for this request."
            )

        if patient.appointments:
            lines.append("Booked appointments from the patient's session:")
            for appointment in patient.appointments:
                lines.append(
                    f"- {appointment.get('appointment_id')}: {appointment.get('visit_reason')} with "
                    f"{appointment.get('dentist_name')} on {appointment.get('date')} "
                    f"{appointment.get('start_time')}-{appointment.get('end_time')} at "
                    f"{appointment.get('branch')} ({appointment.get('status')})"
                )
        else:
            lines.append("The patient has no booked appointments yet.")

        context.extend_instructions(self.source_id, "\n".join(lines))
        print(
            f"[PatientProfileProvider] Injected profile and {len(patient.appointments)} "
            f"appointment(s) for patient {patient.patient_id}."
        )

    async def after_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        if not self._patient_session.identified:
            return

        save_patient_session(self._patient_session)
        print(f"[PatientProfileProvider] Saved session for patient {self._patient_session.patient_id}.")
