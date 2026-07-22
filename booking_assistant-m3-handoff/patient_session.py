"""
Shared patient session for the handoff workflow.

`HandoffBuilder` participants are independent agents whose chat histories are
managed by the orchestration, so there is no single caller-supplied
`AgentSession` to hang per-patient state on (contrast with the base
`booking_assistant-m3`, which threads one `AgentSession` through every turn).

Instead, one mutable `PatientSession` object is created per workflow build and
shared -- by reference -- between:

- the `identify_patient` tool, owned by the booking agent (the only
  participant that actually needs a patient id -- general inquiries do not),
  which fills the state in the first time a patient reaches booking, and
- the context providers on the booking agent (read the state out, save it
  back after each turn).

Because every agent closes over the same object, identifying the patient once
in booking is enough for it to stay identified across handoffs: if the
patient bounces to inquiry and back, booking does not ask again. This is what
"the session gets transferred between agents" means in this demo.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from agent_framework import tool

from tools import (
    appointment_file,
    find_dentist,
    load_patient,
    load_patient_appointments,
    patient_folder,
    read_json,
    write_json,
)


@dataclass
class PatientSession:
    """Mutable per-workflow state shared by every agent in the handoff mesh."""

    patient_id: Optional[str] = None
    profile: dict = field(default_factory=dict)
    appointments: list = field(default_factory=list)
    stored_state: dict = field(default_factory=dict)

    @property
    def identified(self) -> bool:
        return bool(self.patient_id)


def session_file(patient_id: str) -> Path:
    return patient_folder(patient_id) / "session.json"


def load_patient_session(session: PatientSession, patient_id: str) -> None:
    """Populate the shared state from disk: profile.json, session.json, appointments."""

    session.patient_id = patient_id
    session.profile = load_patient(patient_id)
    session.appointments = load_patient_appointments(patient_id)
    session.stored_state = read_json(session_file(patient_id), {}).get("state", {})


def save_patient_session(session: PatientSession) -> None:
    """Write the shared state back to data/patients/<id>/session.json.

    Preserves any keys the base project's serialized AgentSession put in the
    file (session_id, service_session_id, ...) and only refreshes the state
    this demo owns.
    """

    if not session.identified:
        return

    path = session_file(session.patient_id)
    stored = read_json(path, {"type": "session"})
    state = stored.setdefault("state", {})

    session.appointments = load_patient_appointments(session.patient_id)
    state["patient_id"] = session.patient_id
    state["appointments"] = session.appointments

    write_json(path, stored)
    session.stored_state = state


def make_identify_patient(session: PatientSession):
    """Build the identify_patient tool bound to this workflow's shared session."""

    @tool()
    def identify_patient(patient_id: str) -> dict:
        """
        Verify a patient id and load that patient's saved session.

        Must be called once at the start of the conversation, before any
        booking or handoff. On success the patient's profile, past
        appointments, and saved session state become available to every
        specialist agent.
        """

        normalized_id = patient_id.strip().upper()
        profile = load_patient(normalized_id)

        if not profile:
            return {
                "success": False,
                "message": (
                    f"No patient found with id {patient_id}. "
                    "Ask the patient to double-check their id."
                ),
            }

        load_patient_session(session, normalized_id)
        save_patient_session(session)

        print(f"[PatientSession] Loaded session for {normalized_id} ({profile.get('name', '?')}).")

        return {
            "success": True,
            "patient_id": normalized_id,
            "patient_name": profile.get("name", normalized_id),
            "message": f"Session loaded for {profile.get('name', normalized_id)}.",
        }

    return identify_patient


def make_list_appointments(session: PatientSession):
    """Build a list_appointments tool bound to this workflow's shared session.

    Patient id is never a tool argument here: unlike the base project, this demo
    keeps it on the shared `PatientSession` instead of `ctx.session.state`, so the
    tool reads it directly rather than pulling it from function-invocation context.
    """

    @tool()
    def list_appointments() -> dict:
        """
        List every booked appointment for the current patient.

        Reads fresh from disk, so it reflects any appointment booked earlier in
        this same conversation turn -- unlike the profile context, which is only
        as current as the start of the turn.
        """

        if not session.identified:
            return {
                "success": False,
                "message": "No patient has been identified yet.",
            }

        appointments = load_patient_appointments(session.patient_id)
        session.appointments = appointments

        return {
            "success": True,
            "count": len(appointments),
            "appointments": appointments,
        }

    return list_appointments


def make_get_appointment_details(session: PatientSession):
    """Build a get_appointment_details tool bound to this workflow's shared session."""

    @tool()
    def get_appointment_details(appointment_id: str) -> dict:
        """
        Get full details -- including dentist specialty, gender, and languages --
        for one of the current patient's booked appointments.
        """

        if not session.identified:
            return {
                "success": False,
                "message": "No patient has been identified yet.",
            }

        appointment = read_json(appointment_file(session.patient_id, appointment_id), None)

        if not appointment:
            return {
                "success": False,
                "message": f"No appointment found with id {appointment_id}.",
            }

        dentist = find_dentist(appointment["dentist_id"])

        return {
            "success": True,
            "appointment": appointment,
            "dentist": dentist,
        }

    return get_appointment_details
