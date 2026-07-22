# Foundry hosted agents require linux/amd64 images. Build context is the repo
# root (matches the ACR remote build the Foundry Toolkit performs), so run
# this from the repo root, not from booking_assistant-m3-deploy/:
#   docker build --platform linux/amd64 -f booking_assistant-m3-deploy/Dockerfile -t booking-agent:v1 .
FROM python:3.12.13-slim

WORKDIR /app/user_agent

COPY booking_assistant-m3-deploy/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY booking_assistant-m3-deploy/ .

# Container health/readiness and the Responses/Invocations endpoints are served
# on this port by the agent-framework-foundry-hosting protocol libraries.
EXPOSE 8088

CMD ["python", "foundry_host.py"]
