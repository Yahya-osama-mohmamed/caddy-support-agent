"""All configuration, read from the environment."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@127.0.0.1:5432/support_agent"

    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-5"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 3

    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_dim: int = 384

    # Produced by scripts/train_triage.py. Loaded rather than hard-coded so the deployed
    # gate is the one the reported metrics were measured at.
    gate_path: Path = REPO_ROOT / "models" / "gate.json"
    classifier_path: Path = REPO_ROOT / "models" / "triage_clf.pkl"
    prompts_dir: Path = REPO_ROOT / "prompts"

    retrieval_top_k: int = 8

    # Slice 4 budget caps. A turn that would exceed either ends in escalation.
    max_cost_per_request_usd: float = 0.25
    max_daily_cost_usd: float = 25.0
    agent_max_tool_calls: int = 6
    agent_max_wall_seconds: float = 45.0

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()
