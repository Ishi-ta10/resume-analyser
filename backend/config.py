"""Centralised application configuration.

All secrets and tunables are read from environment variables (or a local
`.env` file) via pydantic-settings so nothing is ever hard-coded. Import
`get_settings()` anywhere in the backend to access configuration.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Supabase ---
    supabase_url: str = ""
    supabase_key: str = ""

    # --- Groq ---
    groq_api_key: str = ""
    groq_model_reasoning: str = "llama-3.3-70b-versatile"
    groq_model_fast: str = "llama-3.1-8b-instant"

    # --- Embeddings ---
    embedding_model: str = "all-MiniLM-L6-v2"

    # --- CORS ---
    frontend_origins: str = "http://localhost:5173"

    @property
    def cors_origins(self) -> list[str]:
        """Parse the comma-separated origins string into a clean list."""
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read the environment only once)."""
    return Settings()
