"""
Single-agent Dental Clinic demo.

This defines the agent and serves it through DevUI. For the raw request/
response loop spelled out in a terminal.

Usage:
    python workflow.py
"""

from agent_framework.devui import serve
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential

from llm_config import LLMProviderConfig
from tools import get_all_dentists

llmconfig = LLMProviderConfig()


def build_agent(credential=None):
    """Build a fresh clinic agent.

    `credential` defaults to `AzureCliCredential` for local runs (`workflow.py`,
    `cli.py`), where a developer has already run `az login`. `foundry_host.py`
    passes `DefaultAzureCredential` instead, since the hosted container
    authenticates as its own Foundry-issued Entra agent identity, not a
    developer's CLI session.
    """

    chat_client = FoundryChatClient(
        project_endpoint=llmconfig.foundry_project_endpoint,
        model=llmconfig.foundry_model,
        credential=credential or AzureCliCredential(),
    )

    return chat_client.as_agent(
        instructions=(
            "You are the front desk assistant for Dental Clinic. You can list the "
            "clinic's dentists -- their specialty, branch, and languages -- using "
            "get_all_dentists. You do not have access to appointment booking or "
            "patient data."
        ),
        description="Answers questions about Dental Clinic's dentists.",
        name="clinic_agent",
        tools=[get_all_dentists],
    )


if __name__ == "__main__":
    serve(entities=[build_agent()], auto_open=True, auth_enabled=False)
