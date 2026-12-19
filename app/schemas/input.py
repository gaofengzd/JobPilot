"""Request validation; filesystem paths are internal-only."""

from typing import Self

from pydantic import Field, model_validator

from app.schemas.common import (
    MAX_JOBS_PER_REQUEST,
    Contract,
    HttpLink,
    NonEmptyText,
    NonNegativeInt,
)


class FileAnalysisInput(Contract):
    raw_jobs: list[NonEmptyText] = Field(min_length=1, max_length=MAX_JOBS_PER_REQUEST)
    job_sources: list[HttpLink | None] = Field(
        default_factory=list,
        max_length=MAX_JOBS_PER_REQUEST,
        description=(
            "Optional posting URL for each JD, positionally aligned with raw_jobs. "
            "An omitted list means no source is known for any job."
        ),
    )
    selected_job_index: NonNegativeInt = 0
    need_advice: bool = True

    @model_validator(mode="after")
    def selected_job_exists(self) -> Self:
        if self.selected_job_index >= len(self.raw_jobs):
            raise ValueError("selected_job_index exceeds raw_jobs")
        _check_source_alignment(self.raw_jobs, self.job_sources)
        return self


class AgentInput(FileAnalysisInput):
    resume_text: NonEmptyText


class InternalInput(Contract):
    resume_path: NonEmptyText | None = None
    resume_text: NonEmptyText | None = None
    raw_jobs: list[NonEmptyText] = Field(min_length=1, max_length=MAX_JOBS_PER_REQUEST)
    job_sources: list[HttpLink | None] = Field(
        default_factory=list,
        max_length=MAX_JOBS_PER_REQUEST,
    )
    selected_job_index: NonNegativeInt = 0
    need_advice: bool = True

    @model_validator(mode="after")
    def source_and_selection(self) -> Self:
        if (self.resume_path is None) == (self.resume_text is None):
            raise ValueError("Provide exactly one of resume_path or resume_text")
        if self.selected_job_index >= len(self.raw_jobs):
            raise ValueError("selected_job_index exceeds raw_jobs")
        _check_source_alignment(self.raw_jobs, self.job_sources)
        return self


def _check_source_alignment(raw_jobs: list[str], job_sources: list[str | None]) -> None:
    """Reject a source list that cannot be matched to a JD by position."""
    if job_sources and len(job_sources) != len(raw_jobs):
        raise ValueError("job_sources must be aligned with raw_jobs")
