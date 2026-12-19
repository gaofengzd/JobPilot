"""Additive workbench contracts kept separate from FinalReport."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import Contract, EvidenceRef
from app.schemas.gap import SkillGap


class Preferences(Contract):
    city: str | None = Field(default=None, min_length=1, max_length=100)
    days_per_week: int | None = Field(default=None, ge=1, le=7, strict=True)
    months: int | None = Field(default=None, ge=1, le=36, strict=True)
    available_from: date | None = None


class ConditionResult(Contract):
    key: Literal["city", "days_per_week", "months", "available_from", "education"]
    status: Literal["fit", "conflict", "unknown"]
    detail: str
    evidence: EvidenceRef | None = None
    additional_evidence: list[EvidenceRef] = Field(default_factory=list)


class Preparation(Contract):
    job_title: str
    source: str | None
    resume_evidence: list[EvidenceRef]
    priority_gaps: list[SkillGap]
    questions: list[str]
    intro: str


ApplicationStage = Literal["ready", "applied", "interview", "closed"]


class ApplicationUpdate(Contract):
    stage: ApplicationStage = "ready"
    deadline: date | None = None
    note: str = Field(default="", max_length=2000)


class ApplicationRecord(ApplicationUpdate):
    job_id: UUID
    updated_at: str


class InterviewQuestion(Contract):
    question: str
    outline: list[str]
    resume_evidence: list[EvidenceRef] = Field(default_factory=list)
    jd_evidence: list[EvidenceRef] = Field(default_factory=list)
    needs_personal_example: bool = False


class InterviewCard(Contract):
    job_title: str
    questions: list[InterviewQuestion]
