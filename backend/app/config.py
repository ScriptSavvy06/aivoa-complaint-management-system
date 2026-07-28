"""Application configuration, loaded once from the environment."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    groq_api_key: str = ""

    # Two-tier model routing. The fast model handles the high-volume structured
    # work; llama-3.3-70b-versatile has the larger context and better reasoning,
    # so it handles judgement calls.
    #
    # The assignment specifies gemma2-9b-it for the fast tier, but Groq
    # decommissioned that model -- the API now returns
    # `model_decommissioned` for it. llama-3.1-8b-instant is Groq's documented
    # successor and the same class of model (small, fast, instruction-tuned),
    # so it takes the fast tier. Set GROQ_MODEL_FAST to override.
    groq_model_fast: str = "llama-3.1-8b-instant"
    groq_model_heavy: str = "llama-3.3-70b-versatile"

    # Used when a configured model is retired mid-flight. See services/llm.py.
    groq_model_fallback: str = "llama-3.1-8b-instant"

    database_url: str = "postgresql+psycopg://aivoa:aivoa@localhost:5433/aivoa_qms"

    # The manufacturing site running this QMS. Complaint letters are addressed
    # TO us, so a language model reliably mistakes our own name for the
    # complainant's. We can never be our own customer -- that invariant is
    # enforced in services/normalize.py rather than left to the prompt.
    site_organisation: str = "AIVOA Pharmaceuticals Limited"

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
