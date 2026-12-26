"""Application configuration loaded from environment variables."""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: EvidenceQA/
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "EvidenceQA"
    app_env: str = "development"
    debug: bool = True

    # Database
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'evidenceqa.db').as_posix()}"

    # Security / JWT
    jwt_secret_key: str = "evidenceqa-dev-secret-change-in-production-7f9a2c4e"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # File uploads
    upload_dir: str = str(PROJECT_ROOT / "uploads")
    max_upload_size_mb: int = 5

    # Cloud AI (Google Colab inference server)
    cloud_ai_enabled_default: bool = False
    cloud_ai_base_url: str = ""
    cloud_ai_api_key: str = ""
    cloud_ai_timeout_seconds: float = 60.0

    # NLI Verification thresholds (validate empirically on FEVER dev split)
    nli_entailment_threshold: float = 0.60
    nli_contradiction_threshold: float = 0.60
    nli_min_margin: float = 0.10

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
