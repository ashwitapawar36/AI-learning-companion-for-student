"""Application configuration using Pydantic Settings and portable pathlib paths."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
KNOWLEDGE_BASE_DIR = DATA_DIR / "knowledge_base"
VECTOR_STORE_DIR = DATA_DIR / "vector_store"
DATASETS_DIR = DATA_DIR / "datasets"


class Settings(BaseSettings):
    """Typed environment configuration for the AI Learning Companion."""

    app_name: str = "AI Learning Companion"
    app_env: str = "development"

    db_host: str = "127.0.0.1"
    db_port: int = 5432
    db_name: str = "study_companion"
    db_user: str = "study_app"
    db_password: str = ""

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    backend_url: str = "http://127.0.0.1:8000"

    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # Configurable Phase 2 knowledge classification & adaptive learning thresholds
    knowledge_beginner_max: float = 39.99
    knowledge_intermediate_max: float = 69.99
    knowledge_proficient_max: float = 89.99
    weak_topic_threshold: float = 60.0
    strong_topic_threshold: float = 75.0
    min_questions_for_strong_claim: int = 5
    min_assessments_for_strong_claim: int = 2
    enable_ollama_feedback: bool = True
    ollama_feedback_timeout_seconds: float = 4.0

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sqlalchemy_url(self) -> URL:
        """Build a SQLAlchemy PostgreSQL URL safely without raw string interpolation."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password or None,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
