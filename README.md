# Agents with Microsoft Agent Framework

A hands-on, progressively-built set of examples for learning the
[Microsoft Agent Framework](https://github.com/microsoft/agent-framework) in
Python -- from a single agent with one tool, up through a multi-agent
workflow where one agent hands a conversation off to another.


## Repository structure

```
weather/                          Absolute basics: one agent, one tool, plain OpenAI.

booking_assistant-m1/             M1: one tool, hardcoded data, Azure AI Foundry.
booking_assistant-m2/             M2: real tools/data, context providers,
                                   middleware, persistent per-patient sessions.
booking_assistant-m3/             M3: the same agent, wrapped in a Workflow,
                                   served through DevUI. The base every -m3-* demo clones.

booking_assistant-m3-hitl/        Workflow demo: human-in-the-loop tool approval.

booking_assistant-m3-handoff/     Workflow demo: agents deciding their own control flow.


requirements.txt                  One shared dependency set for every folder above.
```



## Prerequisites

- Python 3.11+
- For the `booking_assistant-m1`/`m2`/`m3`/`m3-hitl`/`m3-handoff` demos: an
  [Azure AI Foundry](https://ai.azure.com/) project and the
  [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli)
  (`az login`) -- these use `FoundryChatClient` + `AzureCliCredential`.
- For `weather`: an OpenAI API key.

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
