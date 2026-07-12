# Human-in-the-Loop

A clone of `booking_assistant-m3` where `book_appointment` requires human approval: the workflow pauses via `request_info` before the tool runs, and resumes only once approved.

## Run

```bash
pip install -r ../requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python workflow.py
```
