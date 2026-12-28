from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "AI Self-Service BI Platform"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "dev-only-change-this-secret-key-before-deployment-32bytes"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    DATABASE_URL: str = (
        "postgresql+psycopg://ai_bi_user:ai_bi_password@localhost:5432/ai_bi_db"
    )
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 50
    MAX_QUERY_ROWS: int = 500
    QUERY_TIMEOUT_SECONDS: int = 10

    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:7b"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = ""
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""

    # Optional initial admin bootstrap (used on startup if configured)
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    ADMIN_FULL_NAME: str = "System Admin"
    RESET_TOKEN_EXPIRE_MINUTES: int = 30

    @field_validator("MAX_UPLOAD_MB")
    @classmethod
    def validate_max_upload_mb(cls, value: int) -> int:
        if value <= 0 or value > 250:
            raise ValueError("MAX_UPLOAD_MB must be between 1 and 250.")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
