"""Application configuration from environment variables and optional Secret Manager."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = 8080

    use_mock_embeddings: bool = True
    use_mock_gemini: bool = True
    seed_sample_docs: bool = True

    gcp_project_id: str = ""
    vertex_location: str = "us-central1"
    vertex_embedding_model: str = "text-embedding-004"
    gemini_model: str = "gemini-2.0-flash-001"

    database_url: str = ""
    use_pgvector: bool = True

    secret_manager_project: str = ""
    secret_database_url_name: str = "domain-rag-database-url"
    secret_gemini_api_key_name: str = "domain-rag-gemini-api-key"
    gemini_api_key: str = ""

    retrieval_top_k: int = 5
    context_char_budget: int = 6000
    chunk_size: int = 700
    chunk_overlap: int = 80
    embedding_dim: int = 256

    litellm_model: str = ""

    sample_docs_dir: str = "data/sample_docs"

    def store_backend(self) -> str:
        return "postgres" if self.database_url else "memory"


def _read_secret(project_id: str, secret_name: str) -> str | None:
    try:
        from google.cloud import secretmanager  # type: ignore[import-not-found]
    except ImportError:
        logger.warning("google-cloud-secret-manager is not installed; skipping Secret Manager")
        return None

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("utf-8")


def apply_secret_manager(settings: Settings) -> Settings:
    """Overlay selected secrets when SECRET_MANAGER_PROJECT is set.

    Failures are logged and the environment values remain in place so local
    development does not depend on GCP.
    """
    if not settings.secret_manager_project:
        return settings

    updates: dict[str, Any] = {}
    if not settings.database_url:
        try:
            value = _read_secret(settings.secret_manager_project, settings.secret_database_url_name)
            if value:
                updates["database_url"] = value
        except Exception:
            logger.exception("Failed to read database URL from Secret Manager")

    if not settings.gemini_api_key:
        try:
            value = _read_secret(settings.secret_manager_project, settings.secret_gemini_api_key_name)
            if value:
                updates["gemini_api_key"] = value
        except Exception:
            logger.exception("Failed to read Gemini API key from Secret Manager")

    if not updates:
        return settings
    return settings.model_copy(update=updates)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    return apply_secret_manager(settings)


def reset_settings_cache() -> None:
    get_settings.cache_clear()
