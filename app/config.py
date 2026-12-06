"""Settings read from environment variables."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str
    data_dir: str
    llm_enabled: bool
    llm_base_url: str
    llm_api_key: str
    llm_model: str


def get_settings() -> Settings:
    """Read the settings from the environment, with defaults that work locally."""
    return Settings(
        db_path=os.getenv("DB_PATH") or "data/movies.db",
        data_dir=os.getenv("DATA_DIR") or "data",
        llm_enabled=(os.getenv("LLM_ENABLED") or "true").lower() == "true",
        llm_base_url=os.getenv("LLM_BASE_URL") or "http://localhost:8080/v1",
        llm_api_key=os.getenv("LLM_API_KEY") or "local",
        llm_model=os.getenv("LLM_MODEL") or "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M",
    )