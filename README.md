# Agents with Microsoft Agent Framework

A hands-on, progressively-built set of examples for learning the
[Microsoft Agent Framework](https://github.com/microsoft/agent-framework) in
Python -- from a single agent with one tool, up through a multi-agent
workflow where one agent hands a conversation off to another.

Every example (past the first) is built around the same running scenario:
an AI booking assistant for a fictional dental clinic, **Bright Smile
Dental Clinic**. Rather than one big project, each folder is a
self-contained snapshot that adds exactly one new idea on top of the last.

## Repository structure

```
weather/                          Absolute basics: one agent, one tool, plain OpenAI.

booking_assistant-m1/             M1: one tool, hardcoded data, Azure AI Foundry.
booking_assistant-m2/             M2: real tools/data, context providers,
                                   middleware, persistent per-patient sessions.
booking_assistant-m3/             M3: the same agent, wrapped in a Workflow,
                                   served through DevUI. The base every -m3-* demo clones.

booking_assistant-m3-hitl/        Workflow demo: human-in-the-loop tool approval.
booking_assistant-m3-state/       Workflow demo: sharing data across workflow steps.
booking_assistant-m3-durable/     Workflow demo: checkpoints -- pause, crash, resume.
booking_assistant-m3-handoff/     Workflow demo: agents deciding their own control flow.

booking-assistant-workflows-story.md   Narrative walkthrough tying the four workflow demos together.
requirements.txt                  One shared dependency set for every folder above.
```

Each folder has its own README with what's new, how to run it, and what to
look at first. Start with whichever one matches what you're trying to learn
-- they don't depend on each other at the code level (nothing imports across
folders), only in the story they tell.

## Two tracks through this repo

**1. The M-track (`booking_assistant-m1` -> `m2` -> `m3`)** -- read these
in order. Each one is a strict superset of the previous, adding one new
building block: a real tool backend, then memory/context/middleware, then a
workflow wrapper. This is "how do you go from a toy agent to something that
looks like a real app."

**2. The workflow demos (`booking_assistant-m3-*`)** -- each of these is an
independent full clone of `booking_assistant-m3`, modified to demonstrate
exactly one [Agent Framework workflow feature](https://learn.microsoft.com/en-us/agent-framework/workflows/):

| Demo | Feature | Needs an LLM? |
|------|---------|----------------|
| [`booking_assistant-m3-hitl`](booking_assistant-m3-hitl/) | Human-in-the-loop tool approval | Yes (Foundry) |
| [`booking_assistant-m3-state`](booking_assistant-m3-state/) | Shared workflow state | No |
| [`booking_assistant-m3-durable`](booking_assistant-m3-durable/) | Checkpoints / crash recovery | No |
| [`booking_assistant-m3-handoff`](booking_assistant-m3-handoff/) | Agent-driven handoff between specialists | Yes (Foundry) |

Read [`booking-assistant-workflows-story.md`](booking-assistant-workflows-story.md)
for the suggested order and the reasoning connecting all four -- it's
written as a workshop script.

## Prerequisites

- Python 3.11+
- For the `booking_assistant-m1`/`m2`/`m3`/`m3-hitl`/`m3-handoff` demos: an
  [Azure AI Foundry](https://ai.azure.com/) project and the
  [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli)
  (`az login`) -- these use `FoundryChatClient` + `AzureCliCredential`.
- For `weather`: an OpenAI API key.
- `booking_assistant-m3-state` and `booking_assistant-m3-durable` need
  **no LLM at all** -- they only exercise workflow-runtime mechanics.

## Setup

```bash
git clone <this-repo-url>
cd agents-with-maf

python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
```

Each folder that needs credentials has its own `.env.example` -- copy it to
`.env` inside that folder and fill in your values:

```bash
cd booking_assistant-m3
cp .env.example .env
az login
python workflow.py
```

`.env` files are git-ignored on purpose -- never commit real credentials.
See each folder's own README for exact run instructions.

## A note on the demo data

`booking_assistant-m2` and every `booking_assistant-m3*` folder ship with a
small seed dataset under `data/` (clinic dentists/slots, two sample
patients, a couple of example appointments) so the demos work immediately
after cloning. `data/patients/*/session.json` files are **not** tracked --
they hold live conversation state and are recreated automatically the
first time you run an agent.

## License

[MIT](LICENSE)
