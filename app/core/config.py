"""Environment settings; loading does not create clients or make network calls."""

from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.exceptions import ConfigurationError
from app.schemas.common import MAX_JOBS_PER_REQUEST

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: HttpUrl | None = None
    llm_structured_method: Literal["json_schema", "json_object", "function_calling"] = (
        "function_calling"
    )
    llm_thinking_type: Literal["enabled", "disabled"] = "disabled"
    llm_max_retries: int = Field(default=1, ge=0, le=2)
    embedding_model: str = ""
    embedding_api_key: SecretStr = SecretStr("")
    embedding_model_path: Path = Path("E:/00project/02agent/models/bge-large-zh-v1.5")
    embedding_device: str = "cpu"
    reranker_model_path: Path = Path("E:/00project/02agent/models/bge-reranker-v2-m3")
    knowledge_dir: Path = PROJECT_ROOT / "data" / "knowledge"
    vector_index_dir: Path = PROJECT_ROOT / "data" / "vector_index"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_capture_content: bool = False
    max_jobs: int = Field(default=20, ge=1, le=MAX_JOBS_PER_REQUEST)
    job_workers: int = Field(default=3, ge=1, le=4)
    max_repair_attempts: int = Field(default=2, ge=0, le=2)
    # A structured-output call that also has to copy long Chinese source text
    # verbatim regularly outlasts a one minute budget on a hosted reasoning
    # model, and a timed-out call is lost work rather than a slow answer.
    request_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)

    def require_llm(self) -> None:
        missing = []
        if not self.llm_model.strip():
            missing.append("LLM_MODEL")
        if not self.llm_api_key.get_secret_value().strip():
            missing.append("LLM_API_KEY")
        if missing:
            raise ConfigurationError("Missing configuration: " + ", ".join(missing))


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        fields = sorted({str(error["loc"][0]) for error in exc.errors()})
        raise ConfigurationError("Invalid configuration fields: " + ", ".join(fields)) from None
