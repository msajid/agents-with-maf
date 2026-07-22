"""
Foundry Hosted Agent entrypoint for the single-agent demo.


Usage:
    python foundry_host.py
"""

from agent_framework_foundry_hosting import ResponsesHostServer
from azure.identity import DefaultAzureCredential

from agent import build_agent

agent = build_agent(credential=DefaultAzureCredential())

server = ResponsesHostServer(agent)

if __name__ == "__main__":
    server.run()
