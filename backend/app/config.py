"""Application settings, loaded from environment variables / .env.

No paid services are required. GitHub access uses an optional personal
access token (free) and AI review uses a locally-running Ollama model
(free, no API key, no per-request cost).
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- GitHub (free) ---
    # Optional: without a token, GitHub's public API still works but is
    # limited to 60 requests/hour instead of 5,000/hour. A "classic" or
    # fine-grained personal access token is free to create.
    github_token: str | None = None
    github_api_base_url: str = "https://api.github.com"

    # --- AI review backend (free, local, no API key) ---
    # Ollama must be installed and running locally: https://ollama.com
    #   ollama pull codellama
    #   ollama serve
    ollama_base_url: str = "http://localhost:11434"
    # phi3:mini (3.8B) is noticeably faster than codellama (7B) on CPU-only
    # hardware while still giving decent code-review suggestions. Swap via
    # OLLAMA_MODEL if you'd rather use codellama or another pulled model.
    ollama_model: str = "phi3:mini"
    # CPU-only local inference is slow, especially for larger models.
    # Default generously; lower it if you have a GPU.
    ollama_timeout_seconds: float = 300.0

    # --- Review behavior ---
    max_files_per_review: int = 15
    max_diff_chars_per_file: int = 6000


@lru_cache
def get_settings() -> Settings:
    return Settings()
