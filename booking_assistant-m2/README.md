# Dentist Booking Assistant -- M2

Real JSON-file tools/data, a declarative YAML agent, context providers, a security middleware, and persistent per-patient sessions, driven from a terminal chat loop.

## Run

```bash
pip install -r ../requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python agent.py        # prompts for a patient id, e.g. P1001
```
