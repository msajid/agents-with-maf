import os
from typing import Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv(override=False) 

class LLMProviderConfig(BaseSettings):
    foundry_project_endpoint: str =  os.environ.get("FOUNDRY_PROJECT_ENDPOINT")   
    foundry_model: str = os.environ.get("FOUNDRY_MODEL", "gpt-5.1")
    # Non-reasoning, low-latency model for triage_agent: it only needs to classify intent
    # and call a handoff tool, so it doesn't benefit from -- and shouldn't pay the latency
    # cost of -- the reasoning model used by the specialists.
    foundry_triage_model: str = os.environ.get("FOUNDRY_TRIAGE_MODEL", "gpt-5-mini")
    default_temperature: Optional[float] = 0.0
    default_max_tokens: Optional[int] = 2048
    application_insights_connection_string: str = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")  
    