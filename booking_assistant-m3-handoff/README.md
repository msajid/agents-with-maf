# Demo 4 -- Handoff (Triage Routes to Inquiry or Booking)

Three agents (`triage`, `inquiry`, `booking`) wired via `HandoffBuilder` in a **full mesh** 

## Run

```bash
pip install -r ../requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python workflow.py      # DevUI (opens in the browser)
python cli.py           # or: the same loop in the terminal
```

