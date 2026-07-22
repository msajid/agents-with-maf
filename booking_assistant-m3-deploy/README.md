# Single-Agent Foundry Deploy Demo

One agent (`clinic_agent`), one hardcoded tool (`get_all_dentists`).

## Run

```bash
pip install -r requirements.txt
az login
cp .env.example .env   # set FOUNDRY_PROJECT_ENDPOINT
python agent.py      # DevUI (opens in the browser)

```

## Deploying as a Foundry Hosted Agent

`foundry_host.py` exposes the same agent through the Foundry Responses
protocol so it can run as a Foundry hosted agent container. Build from the
repo root (see the comment at the top of `Dockerfile`):

```bash
docker build --platform linux/amd64 -f booking_assistant-m3-deploy/Dockerfile -t booking-agent:v1 .
```

### Testing the container locally

The image never bakes in `.env` (it's excluded via `.dockerignore` on
purpose), so pass it at `docker run` time:

```bash
docker run --rm -p 8088:8088 --env-file booking_assistant-m3-deploy/.env booking-agent:v1
```

Note `DefaultAzureCredential` inside the container has no Azure credential
source in this bare `docker run` -- it won't pick up your host's `az login`
session. For a real auth check locally, provide a service principal via
`AZURE_TENANT_ID` / `AZURE_CLIENT_ID` / `AZURE_CLIENT_SECRET` env vars. In the
real deployment this isn't an issue: Foundry injects the hosted agent's own
managed identity automatically.

Once running, drive it from a terminal with `test-hosted-agent.ps1` (see the
script's header comments for local vs. deployed usage).

### Environment variables

`MODEL_DEPLOYMENT_NAME` must match an actual model deployment name in the
target Foundry project (check **Build > Deployments** in the portal, or
`az cognitiveservices account deployment list --name <account> --resource-group <rg>`).
Don't name custom env vars with a `FOUNDRY_` or `AGENT_` prefix -- those are
reserved for platform-injected values (`FOUNDRY_PROJECT_ENDPOINT` etc.) and
the hosted agent rejects deployments that redeclare them.

### Deploying a new version

Either redeploy from VS Code (Command Palette -> `Foundry Toolkit: Deploy
Hosted Agent`), or push a new image tag to ACR and register a new version
directly:

```bash
az acr login --name 69df4fcprojdefaultba94acr
docker tag booking-agent:v1 69df4fcprojdefaultba94acr.azurecr.io/agentswithmaf:v2
docker push 69df4fcprojdefaultba94acr.azurecr.io/agentswithmaf:v2
```

```bash
TOKEN=$(az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv)
BASE_URL="https://newfoundry00000001eus2.services.ai.azure.com/api/projects/proj-default"

curl -X POST "$BASE_URL/agents/agents-with-maf/versions?api-version=v1" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{
    "definition": {
      "kind": "hosted",
      "container_configuration": { "image": "69df4fcprojdefaultba94acr.azurecr.io/agentswithmaf:v2" },
      "cpu": "2.0", "memory": "4.0Gi",
      "protocol_versions": [{ "protocol": "responses", "version": "1.0.0" }],
      "environment_variables": { "MODEL_DEPLOYMENT_NAME": "gpt-5.2" }
    }
  }'
```

Poll for `status: active`:

```bash
curl -s "$BASE_URL/agents/agents-with-maf/versions/<n>?api-version=v1" -H "Authorization: Bearer $TOKEN"
```
