# Dentist Booking Assistant -- M3

The agent (now with a `UserMemoryProvider` that remembers durable facts from patient messages) wrapped in an Agent Framework Workflow and served through DevUI instead of a terminal loop.

## Run

```bash
pip install -r ../requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python workflow.py
```
