"""Local library contracts, independent from the analysis report format."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from app.schemas.common import MAX_JOBS_PER_REQUEST, Contract, HttpLink, NonEmptyText
from app.schemas.report import FinalReport
from app.schemas.workbench import ConditionResult, Preferences

Interest = Literal["pending", "interested", "deferred", "archived"]
JDText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000)]


class JobDraft(Contract):
    text: JDText
    source: HttpLink | None = None
    title: str | None = Field(default=None, max_length=240)
    company: str | None = Field(default=None, max_length=240)
    city: str | None = Field(default=None, max_length=240)


class ImportRequest(Contract):
    url: HttpLink
    query: str = Field(default="", max_length=120)


class LibraryJob(JobDraft):
    id: UUID
    interest: Interest
    note: str
    card_label: str | None = None
    created_at: str
    updated_at: str


class JobMark(Contract):
    interest: Interest
    note: str = Field(default="", max_length=2000)


class JobCardLabel(Contract):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ResumeDraft(Contract):
    name: NonEmptyText = Field(max_length=160)
    text: NonEmptyText = Field(max_length=500_000)


class SavedResume(Contract):
    id: UUID
    name: str
    created_at: str
    has_original_file: bool = False


class SavedRunInput(Contract):
    quick_compare: bool = True
    operation_id: str | None = Field(default=None, max_length=200)
    resume_id: UUID
    job_ids: list[UUID] = Field(min_length=1, max_length=MAX_JOBS_PER_REQUEST)
    need_advice: bool = False
    preferences: Preferences = Field(default_factory=Preferences)

    @model_validator(mode="after")
    def unique_jobs(self):
        if len(self.job_ids) != len(set(self.job_ids)):
            raise ValueError("岗位不能重复选择")
        return self


class PreviewRunInput(Contract):
    resume_id: UUID
    job: JobDraft
    preferences: Preferences = Field(default_factory=Preferences)


class InstantRunInput(Contract):
    resume_id: UUID
    operation_id: str | None = Field(default=None, max_length=200)
    jobs: list[JobDraft] = Field(min_length=1, max_length=MAX_JOBS_PER_REQUEST)
    need_advice: bool = True
    preferences: Preferences = Field(default_factory=Preferences)


class InstantReport(FinalReport):
    detail_token: UUID | None = None
    conditions: dict[int, list[ConditionResult]] = Field(default_factory=dict)


class PreviewRun(Contract):
    report: FinalReport
    conditions: dict[int, list[ConditionResult]]


class RunSummary(Contract):
    id: UUID
    resume_id: UUID
    resume_name: str
    created_at: str
    job_count: int
    status: Literal["success", "partial", "failed"]


class SavedRun(RunSummary):
    jobs: list[LibraryJob]
    report: FinalReport
    conditions: dict[int, list[ConditionResult]] = Field(default_factory=dict)
    detail_reports: dict[int, FinalReport] = Field(default_factory=dict)
