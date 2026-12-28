"""Interview session contracts: company notes, plan, practice and debrief (R13)."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import Contract, EvidenceRef, HttpLink, NonEmptyText
from app.schemas.dossier import AnswerDraft, FactDraft
from app.schemas.resume_variant import FactRef

CompanyNoteCategory = Literal["company_fact", "job_text", "personal_judgment", "unverified"]
SessionStatus = Literal["active", "closed"]
PlanCategory = Literal["project", "technical", "behavior", "verification", "counter"]
CoachMode = Literal["local", "assisted"]
StarLabel = Literal["situation", "task", "action", "result", "reflection"]


class CompanyNoteCreate(Contract):
    title: NonEmptyText = Field(max_length=240)
    source_url: HttpLink | None = None
    excerpt: NonEmptyText = Field(max_length=10000)
    observed_on: date
    category: CompanyNoteCategory = "company_fact"


class CompanyNote(CompanyNoteCreate):
    id: UUID
    job_id: UUID
    revision: int = Field(ge=1, strict=True)
    created_at: str


class CompanyNotePatch(Contract):
    expected_revision: int = Field(ge=1, strict=True)
    title: NonEmptyText | None = Field(default=None, max_length=240)
    source_url: HttpLink | None = None
    excerpt: NonEmptyText | None = Field(default=None, max_length=10000)
    observed_on: date | None = None
    category: CompanyNoteCategory | None = None


class SessionCreate(Contract):
    attempt_id: UUID | None = None
    run_id: UUID | None = None
    job_index: int | None = Field(default=None, ge=0, strict=True)
    mode: CoachMode = "local"

    @model_validator(mode="after")
    def _context_exactly_one(self):
        via_attempt = self.attempt_id is not None
        via_run = self.run_id is not None or self.job_index is not None
        if via_attempt == via_run:
            raise ValueError("请二选一：提供 attempt_id，或同时提供 run_id 与 job_index")
        if via_run and (self.run_id is None or self.job_index is None):
            raise ValueError("run_id 与 job_index 必须同时提供")
        return self


class StarStep(Contract):
    label: StarLabel
    prompt: NonEmptyText
    evidence: list[EvidenceRef] = Field(default_factory=list)
    needs_input: bool = False


class PlanQuestion(Contract):
    question_id: str
    category: PlanCategory
    prompt: NonEmptyText
    jd_refs: list[EvidenceRef] = Field(default_factory=list)
    fact_refs: list[FactRef] = Field(default_factory=list)
    outline: list[str] = Field(default_factory=list)
    star: list[StarStep] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)


class InterviewPlan(Contract):
    session_id: UUID
    job_id: UUID
    job_title: str
    source_label: str
    variant_id: UUID | None = None
    questions: list[PlanQuestion] = Field(default_factory=list)


class Feedback(Contract):
    grounded: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    unverified: list[str] = Field(default_factory=list)
    follow_up: str | None = None


class AnswerCreate(Contract):
    question_id: str
    answer: NonEmptyText = Field(max_length=5000)
    mode: CoachMode = "local"
    model_authorized: bool = False


class InterviewTurn(Contract):
    id: UUID
    session_id: UUID
    question_id: str
    answer: str
    feedback: Feedback
    requested_mode: CoachMode = "local"
    effective_mode: CoachMode = "local"
    degraded_reason: str | None = None
    created_at: str


class Debrief(Contract):
    actual_questions: list[str] = Field(default_factory=list, max_length=200)
    reflection: str = Field(default="", max_length=10000)
    todos: list[str] = Field(default_factory=list, max_length=200)
    save_as_fact: FactDraft | None = None
    save_as_answer: AnswerDraft | None = None
    saved_fact_id: UUID | None = None
    saved_answer_id: UUID | None = None


class InterviewSession(Contract):
    id: UUID
    attempt_id: UUID | None = None
    run_id: UUID
    job_index: int
    job_id: UUID
    variant_id: UUID | None = None
    variant_revision: int | None = Field(default=None, ge=1, strict=True)
    status: SessionStatus
    revision: int = Field(ge=1, strict=True)
    plan: InterviewPlan
    turns: list[InterviewTurn] = Field(default_factory=list)
    debrief: Debrief | None = None
    created_at: str
