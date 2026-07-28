"""Application configuration, loaded once from the environment."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    groq_api_key: str = ""

    # Two-tier model routing. gemma2-9b-it is fast and cheap, so it handles the
    # high-volume structured work; llama-3.3-70b-versatile has the larger
    # context and better reasoning, so it handles judgement calls.
    groq_model_fast: str = "gemma2-9b-it"
    groq_model_heavy: str = "llama-3.3-70b-versatile"

    database_url: str = "postgresql+psycopg://aivoa:aivoa@localhost:5432/aivoa_qms"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
