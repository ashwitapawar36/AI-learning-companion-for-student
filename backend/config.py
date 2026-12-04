"""Application configuration using Pydantic Settings and portable pathlib paths."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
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
    ollama_tutor_timeout_seconds: float = 120.0
    ollama_temperature: float = 0.3
    ollama_max_output_tokens: int = 768
    ollama_context_window: int = 4096
    ollama_keep_alive: str = "5m"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_batch_size: int = 16
    rag_chunk_size_tokens: int = 350
    rag_chunk_overlap_tokens: int = 60
    rag_candidate_top_k: int = 10
    rag_context_top_k: int = 5
    rag_min_similarity_threshold: float = 0.58
    max_upload_size_mb: int = 25
    max_chat_history_messages: int = 8
    document_storage_dir: str = "storage/uploads"
    faiss_index_dir: str = "storage/vector_indexes"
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

    # Phase 4: Intelligent Study Planner, Resources, Practice & Spaced Repetition
    default_study_plan_days: int = Field(default=7, ge=1, le=30)
    default_study_session_minutes: int = Field(default=25, ge=10, le=180)
    default_break_minutes: int = Field(default=5, ge=0, le=60)
    max_study_plan_days: int = Field(default=30, ge=1, le=90)
    max_practice_questions: int = Field(default=20, ge=1, le=50)

    priority_knowledge_gap_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    priority_exam_urgency_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    priority_goal_relevance_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    priority_revision_urgency_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    priority_reported_difficulty_weight: float = Field(default=0.10, ge=0.0, le=1.0)

    revision_intervals_days: str = "1,3,7,14,30"
    daily_revision_limit: int = Field(default=5, ge=1, le=25)
    enable_ai_practice_generation: bool = True
    study_session_abandonment_hours: int = Field(default=4, ge=1, le=24)
    study_session_heartbeat_grace_minutes: int = Field(default=20, ge=5, le=120)

    @model_validator(mode="after")
    def _validate_phase4_weights_and_intervals(self) -> "Settings":
        total = (
            self.priority_knowledge_gap_weight
            + self.priority_exam_urgency_weight
            + self.priority_goal_relevance_weight
            + self.priority_revision_urgency_weight
            + self.priority_reported_difficulty_weight
        )
        if abs(total - 1.0) > 0.02:
            raise ValueError(
                f"Topic priority weights must sum to approximately 1.0 (got {total:.3f})."
            )
        parsed = self.parsed_revision_intervals
        if not parsed or any(parsed[i] >= parsed[i + 1] for i in range(len(parsed) - 1)):
            raise ValueError("REVISION_INTERVALS_DAYS must be strictly increasing positive integers.")
        return self

    @property
    def parsed_revision_intervals(self) -> list[int]:
        """Parse comma-separated spaced repetition intervals into sorted positive integers."""
        values: list[int] = []
        for token in (self.revision_intervals_days or "").split(","):
            cleaned = token.strip()
            if not cleaned:
                continue
            num = int(cleaned)
            if num <= 0:
                raise ValueError("Revision interval days must be > 0.")
            values.append(num)
        return values or [1, 3, 7, 14, 30]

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

    def resolve_upload_dir(self) -> Path:
        """Return resolved Path for private student study material uploads."""
        p = Path(self.document_storage_dir)
        return p if p.is_absolute() else (BASE_DIR / p).resolve()

    def resolve_faiss_dir(self) -> Path:
        """Return resolved Path for isolated per-student FAISS vector indexes."""
        p = Path(self.faiss_index_dir)
        return p if p.is_absolute() else (BASE_DIR / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
