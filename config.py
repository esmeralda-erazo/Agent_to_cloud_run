"""
config.py
---------
Central configuration module. All settings are loaded from environment
variables so the container remains immutable across environments.
"""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── LLM ──────────────────────────────────────────────────────────────────
    # API key para Gemini (o cualquier proveedor compatible con OpenAI).
    # Gemini expone un endpoint compatible: generativelanguage.googleapis.com/v1beta/openai/
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    openai_base_url: str = os.getenv(
        "OPENAI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    llm_model: str = os.getenv("LLM_MODEL", "gemini-2.0-flash")

    # ── BigQuery ──────────────────────────────────────────────────────────────
    # GCP project that hosts the BigQuery dataset
    gcp_project_id: str = os.getenv("GCP_PROJECT_ID", "")
    bq_dataset: str = os.getenv("BQ_DATASET", "webinar_liseth")

    # Optional: path to a service-account JSON key (not needed on Cloud Run
    # when the service account is attached to the revision)
    google_application_credentials: str = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS", ""
    )

    # ── Application ───────────────────────────────────────────────────────────
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    max_result_rows: int = int(os.getenv("MAX_RESULT_ROWS", "20"))

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()
