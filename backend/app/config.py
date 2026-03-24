"""Application settings, env vars, model config, and temperature settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve .env: backend runs from backend/, .env lives at project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE if _ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = f"sqlite+aiosqlite:///{(_PROJECT_ROOT / 'data' / 'resumeforge.db').as_posix()}"

    # API keys (loaded from env: ANTHROPIC_API_KEY, OPENAI_API_KEY)
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # Data paths
    data_dir: Path = _PROJECT_ROOT / "data"
    models_cache_dir: Path = _PROJECT_ROOT / "data" / "models"

    # Logging: DEBUG | INFO | WARNING | ERROR (env LOG_LEVEL; DEBUG=1 also enables DEBUG)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @model_validator(mode="after")
    def _log_level_from_debug_env(self):
        import os

        dbg = os.environ.get("DEBUG", "").strip().lower()
        if dbg in ("1", "true", "yes"):
            return self.model_copy(update={"log_level": "DEBUG"})
        return self

    # Task-specific model and temperature config
    # Generation
    generation_provider: Literal["anthropic", "openai"] = "anthropic"
    generation_model: str = "claude-sonnet-4-20250514"
    generation_temperature: float = 0.3
    generation_max_tokens: int = 8192

    # Checker (Haiku; NLI is primary for hallucination detection)
    checker_provider: Literal["anthropic", "openai"] = "anthropic"
    checker_model: str = "claude-haiku-4-5-20251001"
    checker_temperature: float = 0.0
    checker_max_tokens: int = 8192

    # HR Reviewer
    reviewer_provider: Literal["anthropic", "openai"] = "anthropic"
    reviewer_model: str = "claude-sonnet-4-20250514"
    reviewer_temperature: float = 0.2
    reviewer_max_tokens: int = 8192

    # Resume parsing (import)
    resume_parse_provider: Literal["anthropic", "openai"] = "anthropic"
    resume_parse_model: str = "claude-sonnet-4-20250514"
    resume_parse_temperature: float = 0.0
    resume_parse_max_tokens: int = 4096

    # Bullet improvement
    bullet_improvement_provider: Literal["anthropic", "openai"] = "anthropic"
    bullet_improvement_model: str = "claude-sonnet-4-20250514"
    bullet_improvement_temperature: float = 0.3
    bullet_improvement_max_tokens: int = 2048

    # Q&A Generator (application questions)
    qa_provider: Literal["anthropic", "openai"] = "anthropic"
    qa_model: str = "claude-sonnet-4-20250514"
    qa_temperature: float = 0.35
    qa_max_tokens: int = 8192

    # Q&A Classifier (question categorization; Haiku for cost savings)
    qa_classifier_provider: Literal["anthropic", "openai"] = "anthropic"
    qa_classifier_model: str = "claude-haiku-4-5-20251001"
    qa_classifier_temperature: float = 0.0
    qa_classifier_max_tokens: int = 2048
    qa_use_llm_classifier: bool = False
    qa_use_llm_polish: bool = False
    qa_merge_tone_in_generation: bool = True

    # Tone extraction (Haiku for cost savings)
    tone_model: str = "claude-haiku-4-5-20251001"

    # Gap verification (Haiku for simple binary classification)
    gap_verification_model: str = "claude-haiku-4-5-20251001"

    # HR Reviewer baseline (Haiku for delta comparison only)
    reviewer_baseline_model: str = "claude-haiku-4-5-20251001"

    # JD requirement extraction cache (skip re-extraction on regenerate)
    cache_jd_requirements: bool = True

    # Bullet sample generation (dev/demo only; disable in production)
    allow_sample_generation: bool = False

    # Google OAuth — Web client JSON path (matches GOOGLE_DOCS_EXPORT_SETUP.md); token stored under data_dir
    google_credentials_path: Path = _PROJECT_ROOT / "backend" / "data" / "credentials.json"
    google_oauth_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"
    google_oauth_success_redirect: str = "http://localhost:5173/settings?google_auth=success"

    @field_validator("google_oauth_redirect_uri", mode="before")
    @classmethod
    def normalize_google_oauth_redirect_uri(cls, v: object) -> str:
        """Strip whitespace and trailing slashes — Google treats /callback and /callback/ as different."""
        if v is None or v == "":
            return "http://localhost:8000/api/auth/google/callback"
        s = str(v).strip()
        while len(s) > 1 and s.endswith("/"):
            s = s.rstrip("/")
        return s

    # NLI model
    nli_model_name: str = "cross-encoder/nli-deberta-v3-base"

    def ensure_dirs(self) -> None:
        """Ensure data directories exist."""
        for dir_path in [
            self.data_dir,
            self.data_dir / "logs",
            self.models_cache_dir,
        ]:
            dir_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
