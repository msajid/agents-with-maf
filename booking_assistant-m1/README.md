# Dentist Booking Assistant -- M1

A single Agent Framework agent with one hardcoded tool (`get_all_dentists`), backed by Azure AI Foundry and served through DevUI.

## Run

```bash
pip install -r ../requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python agent.py
```
