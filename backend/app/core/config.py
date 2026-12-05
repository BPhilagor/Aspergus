"""Application settings loaded from environment variables."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Final

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL: Final[str] = "sqlite:///./data/app.sqlite3"
DEFAULT_UPLOAD_DIR: Final[Path] = Path("./data/uploads")
DEFAULT_SESSION_COOKIE_NAME: Final[str] = "lp_session"
DEFAULT_SESSION_TTL_HOURS: Final[int] = 168
DEFAULT_PUBLICAI_BASE_URL: Final[str] = "https://api.publicai.co/v1"
DEFAULT_GENERATION_MODEL: Final[str] = "swiss-ai/apertus-v1.5-70b"
DEFAULT_CHAT_MODEL: Final[str] = "swiss-ai/apertus-v1.5-8b"
DEFAULT_AGENT_MODEL: Final[str] = "swiss-ai/apertus-v1.5-70b"
DEFAULT_LLM_TIMEOUT_SECONDS: Final[float] = 60.0
DEFAULT_MAX_UPLOAD_BYTES: Final[int] = 10 * 1024 * 1024
DEFAULT_LLM_MAX_RETRIES: Final[int] = 2
DEFAULT_LLM_RETRY_BACKOFF_SECONDS: Final[float] = 1.0
DEFAULT_LLM_CACHE_DIR: Final[Path] = Path("./data/llm-cache")
ENV_FILES: Final[tuple[str, ...]] = (".env", "../.env")


class AppEnv(StrEnum):
    """Deployment environment of the application."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TEST = "test"


class LLMCacheMode(StrEnum):
    """How the LLM response cache is used (DEMO-02)."""

    OFF = "off"
    READ = "read"
    READ_WRITE = "read_write"


class Settings(BaseSettings):
    """Single settings object for the whole backend.

    Every value can be overridden by an environment variable of the same name
    (case-insensitive). See `.env.example` at the repository root.
    """

    model_config = SettingsConfigDict(env_file=ENV_FILES, extra="ignore")

    app_env: AppEnv = AppEnv.DEVELOPMENT
    log_level: str = "INFO"
    database_url: str = DEFAULT_DATABASE_URL
    upload_dir: Path = DEFAULT_UPLOAD_DIR
    max_upload_bytes: int = Field(default=DEFAULT_MAX_UPLOAD_BYTES, gt=0)
    cors_origins: list[str] = Field(default_factory=list)

    session_cookie_name: str = DEFAULT_SESSION_COOKIE_NAME
    session_cookie_secure: bool = False
    session_ttl_hours: int = Field(default=DEFAULT_SESSION_TTL_HOURS, gt=0)

    publicai_base_url: str = DEFAULT_PUBLICAI_BASE_URL
    publicai_api_key: SecretStr = SecretStr("")
    llm_model_generation: str = DEFAULT_GENERATION_MODEL
    llm_model_chat: str = DEFAULT_CHAT_MODEL
    llm_model_agent: str = DEFAULT_AGENT_MODEL
    llm_model_translation: str = DEFAULT_GENERATION_MODEL
    llm_timeout_seconds: float = Field(default=DEFAULT_LLM_TIMEOUT_SECONDS, gt=0)
    llm_max_retries: int = Field(default=DEFAULT_LLM_MAX_RETRIES, ge=0)
    llm_retry_backoff_seconds: float = Field(default=DEFAULT_LLM_RETRY_BACKOFF_SECONDS, ge=0)
    llm_cache_mode: LLMCacheMode = LLMCacheMode.OFF
    llm_cache_dir: Path = DEFAULT_LLM_CACHE_DIR


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, loaded once.

    Returns:
        The cached settings instance.
    """
    return Settings()
