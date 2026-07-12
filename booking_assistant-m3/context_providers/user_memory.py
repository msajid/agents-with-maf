import json
import re
from pathlib import Path
from typing import Any

from agent_framework import AgentSession, ContextProvider, Message, SessionContext

from tools import patient_folder, read_json, write_json

EXTRACTION_INSTRUCTIONS = """
You extract durable, long-term facts worth remembering about a dental patient from their
chat message(s). Only include things useful in future conversations, such as:
- stated preferences (branch, dentist gender, time of day, communication style)
- allergies, medical conditions, or dental history relevant to booking
- personal details the patient shares about themselves (family, occupation, etc.)
- anything the patient explicitly asks to be remembered

Do not include:
- one-off booking details already captured by the appointment system (slot ids, dates already booked)
- small talk or anything with no future relevance
- information already listed as an already-known memory

Respond with strict JSON only, no markdown fences, in this exact shape:
{"memories": ["short factual statement", "..."]}
If there is nothing worth remembering, respond with {"memories": []}.
""".strip()


def memories_file(patient_id: str) -> Path:
    return patient_folder(patient_id) / "memories" / "memories.json"


def load_memories(patient_id: str) -> list[str]:
    data = read_json(memories_file(patient_id), {"memories": []})
    return data.get("memories", [])


def save_memories(patient_id: str, memories: list[str]) -> None:
    write_json(memories_file(patient_id), {"memories": memories})


class UserMemoryProvider(ContextProvider):
    """Remembers durable facts about a patient, learned only from the patient's own messages.

    before_run loads any memories already saved for the patient (patients/<id>/memories/memories.json)
    and injects them as instructions so the agent can use them without re-asking.

    after_run looks only at the user's input messages for the turn -- never the assistant's
    reply -- and asks the model to pull out anything worth remembering long-term. If the patient
    explicitly used the word "remember", that message is always captured as a memory even if the
    extraction call fails or misses it.
    """

    def __init__(self) -> None:
        super().__init__("user-memory")

    async def before_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        patient_id = session.state.get("patient_id")

        if not patient_id:
            return

        memories = load_memories(patient_id)
        state["memories"] = memories

        if memories:
            bullet_list = "\n".join(f"- {memory}" for memory in memories)
            context.extend_instructions(
                self.source_id,
                "Known long-term facts about this patient, remembered from earlier conversations. "
                f"Use them naturally and do not ask the patient for this information again:\n{bullet_list}",
            )
            print(f"[UserMemoryProvider] Loaded {len(memories)} memories for patient {patient_id}.")

    async def after_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        patient_id = session.state.get("patient_id")

        if not patient_id:
            return

        user_messages = [
            message
            for message in context.input_messages
            if message.role == "user" and message.text and message.text.strip()
        ]

        if not user_messages:
            return

        existing_memories = state.get("memories") or load_memories(patient_id)
        new_memories = await self._extract_memories(agent, user_messages, existing_memories)

        if not new_memories:
            return

        updated_memories = existing_memories + new_memories
        save_memories(patient_id, updated_memories)
        state["memories"] = updated_memories
        print(f"[UserMemoryProvider] Saved {len(new_memories)} new memories for patient {patient_id}: {new_memories}")

    async def _extract_memories(
        self,
        agent: Any,
        user_messages: list[Message],
        existing_memories: list[str],
    ) -> list[str]:
        combined_text = "\n".join(message.text for message in user_messages)

        extracted: list[str] = []

        try:
            known_memories = "\n".join(f"- {memory}" for memory in existing_memories) or "(none yet)"
            extraction_prompt = (
                f"{EXTRACTION_INSTRUCTIONS}\n\n"
                f"Already-known memories:\n{known_memories}\n\n"
                f"Patient message(s) from this turn:\n{combined_text}"
            )
            response = await agent.client.get_response(messages=[Message("user", [extraction_prompt])])
            extracted = self._parse_memories(response.text)
        except Exception as exc:
            print(f"[UserMemoryProvider] Memory extraction failed, falling back to keyword check: {exc}")

        # Guarantee explicit "remember" requests are captured even if the extraction
        # call above failed outright or came back empty-handed.
        if not extracted and "remember" in combined_text.lower():
            for message in user_messages:
                if "remember" in message.text.lower():
                    fallback_memory = message.text.strip()
                    if fallback_memory not in extracted:
                        extracted.append(fallback_memory)

        seen = set(existing_memories)
        deduped_memories: list[str] = []

        for memory in extracted:
            if memory and memory not in seen:
                deduped_memories.append(memory)
                seen.add(memory)

        return deduped_memories

    @staticmethod
    def _parse_memories(text: str) -> list[str]:
        if not text:
            return []

        cleaned = text.strip()

        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            return []

        if not isinstance(data, dict):
            return []

        memories = data.get("memories", [])

        if not isinstance(memories, list):
            return []

        return [str(memory).strip() for memory in memories if str(memory).strip()]
