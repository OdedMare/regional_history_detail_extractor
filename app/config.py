"""Settings, read from the environment (prefix `RHX_`) and an optional `.env`.

Mirrors PakashAgent's `common/config.py`: an OpenAI-compatible endpoint
(default: a local Ollama), the API key read UNPREFIXED as the OpenAI SDK
expects, and a Postgres URL that may be pasted in JDBC form.
"""

from functools import lru_cache
from typing import Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RHX_", env_file=".env", extra="ignore",
    )

    # --- Model -----------------------------------------------------------
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "gemma3:27b"
    openai_api_key: str = Field(
        default="", validation_alias=AliasChoices("OPENAI_API_KEY", "RHX_OPENAI_API_KEY"),
    )
    llm_timeout_seconds: float = 300.0
    """Read ceiling of ONE completion. 0 = no read limit (connect stays bounded)."""
    llm_reasoning_effort: str = ""
    """off/low/medium/high for reasoning models; empty sends nothing."""
    llm_max_concurrency: int = 4
    """Completions in flight during a batch. Ollama: 1-2; vLLM/TGI: 16+."""

    # --- Database --------------------------------------------------------
    database_url: str = "postgresql://localhost:5432/spear"
    database_user: str = ""
    database_password: str = ""
    database_host: str = ""
    database_port: Optional[int] = None
    database_name: str = ""
    database_schema: str = "regional_history"
    database_table: str = "temp_data_store"
    database_pool_size: int = 8
    auto_migrate: bool = True
    """Add the `id`, `extracted_at` and `extraction` columns at startup."""

    # --- Extraction ------------------------------------------------------
    timezone: str = "Asia/Jerusalem"
    """The zone `insert_time` and `event_time` are written in (naive columns)."""
    max_lookback_days: int = 14
    """An event time further before insert_time than this is rejected."""
    max_lookahead_hours: int = 24
    """An event time further after insert_time than this is rejected."""

    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def _strip_jdbc(cls, value: str) -> str:
        """`jdbc:postgresql://...` is accepted, as in PakashAgent."""
        value = value.strip()
        return value[len("jdbc:"):] if value.startswith("jdbc:") else value

    @field_validator("llm_base_url")
    @classmethod
    def _strip_operation(cls, value: str) -> str:
        """A pasted `.../chat/completions` would 404: the SDK appends it."""
        value = value.strip().rstrip("/")
        for suffix in ("/chat/completions", "/completions"):
            if value.endswith(suffix):
                value = value[: -len(suffix)]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
