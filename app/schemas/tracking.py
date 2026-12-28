"""Application tracking contracts: attempts, events, reminders and stats (R12)."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import Contract

EventKind = Literal[
    "prepared",
    "submitted",
    "replied",
    "written_test",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
    "corrected",
]
EventSource = Literal["manual", "feedback"]
ReminderStatus = Literal["open", "done", "postponed", "cancelled"]
GroupBy = Literal["channel", "variant", "role"]

# Feedback kinds that count as a real, human-confirmed reply (an automatic
# receipt or the user's own follow-up nudge is not feedback).
FEEDBACK_KINDS: frozenset[str] = frozenset(
    {"replied", "written_test", "interview", "offer", "rejected"}
)


class AttemptCreate(Contract):
    variant_id: UUID | None = None
    source_type: Literal["variant", "other", "unknown"] = "unknown"
    operation_id: str | None = Field(default=None, max_length=200)
    variant_revision: int | None = Field(default=None, ge=1, strict=True)
    kit_id: UUID | None = None
    channel: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _variant_consistency(self):
        if (self.variant_id is None) != (self.variant_revision is None):
            raise ValueError("variant_id 与 variant_revision 必须同时提供")
        if self.variant_id is not None and self.source_type == "unknown":
            self.source_type = "variant"
        if self.variant_id is None and self.source_type == "variant":
            raise ValueError("未提供定稿时不能将来源标为 variant")
        return self


class Attempt(Contract):
    id: UUID
    job_id: UUID
    source_type: Literal["variant", "other", "unknown"] = "unknown"
    ordinal: int = Field(ge=1, strict=True)
    variant_id: UUID | None = None
    variant_revision: int | None = None
    kit_id: UUID | None = None
    applied_at: str | None = None
    channel: str | None = None
    outcome: str | None = None
    closed_at: str | None = None
    revision: int = Field(ge=1, strict=True)


class EventCreate(Contract):
    kind: EventKind
    occurred_at: str
    expected_revision: int = Field(ge=1, strict=True)
    idempotency_key: str | None = Field(default=None, max_length=200)
    note: str = Field(default="", max_length=2000)
    source: EventSource = "manual"
    supersedes_id: UUID | None = None


class ApplicationEvent(Contract):
    id: UUID
    attempt_id: UUID
    kind: str
    occurred_at: str
    recorded_at: str
    source: EventSource
    effective_stage: str
    note: str = ""
    idempotency_key: str | None = None
    supersedes_id: UUID | None = None


class Timeline(Contract):
    job_id: UUID
    attempts: list[Attempt] = Field(default_factory=list)
    events: list[ApplicationEvent] = Field(default_factory=list)
    current_stage: str = "ready"


class ReminderCreate(Contract):
    due_at: str
    timezone: str = Field(default="Asia/Shanghai", max_length=100)


class Reminder(Contract):
    id: UUID
    attempt_id: UUID
    due_at: str
    timezone: str
    status: ReminderStatus
    needs_reschedule: bool = False
    revision: int = Field(ge=1, strict=True)


class ReminderPatch(Contract):
    expected_revision: int = Field(ge=1, strict=True)
    status: ReminderStatus
    due_at: str | None = None


# --------------------------------------------------------------------------
# Feedback preview (R12.5–12.6)
# --------------------------------------------------------------------------


class FeedbackCandidate(Contract):
    company: str | None = None
    title: str | None = None
    date: str | None = None
    event_kind: EventKind | None = None
    quote: str = ""
    ambiguous: bool = False


class FeedbackPreview(Contract):
    candidates: list[FeedbackCandidate] = Field(default_factory=list)
    matched_job_ids: list[UUID] = Field(default_factory=list)
    ambiguous_fields: list[str] = Field(default_factory=list)


class FeedbackConfirm(Contract):
    job_id: UUID
    attempt_id: UUID | None = None
    event_kind: EventKind
    occurred_at: str | None = None
    note: str = Field(default="", max_length=2000)
    create_new_attempt: bool = False


# --------------------------------------------------------------------------
# Stats (R12.8)
# --------------------------------------------------------------------------


class StatGroup(Contract):
    key: str
    count: int = Field(ge=0, strict=True)
    numerator: int = Field(ge=0, strict=True)
    denominator: int = Field(ge=0, strict=True)
    ratio: float | None = None
    small_sample: bool = False


class ApplicationStats(Contract):
    from_: str
    to: str
    cutoff: str
    included: int = Field(ge=0, strict=True)
    unknown_date: int = Field(ge=0, strict=True)
    distinct_jobs: int = Field(ge=0, strict=True)
    excluded_reasons: list[str] = Field(default_factory=list)
    pending: int = Field(ge=0, strict=True)
    feedback_numerator: int = Field(ge=0, strict=True)
    feedback_rate: float | None = None
    interview_numerator: int = Field(ge=0, strict=True)
    interview_rate: float | None = None
    offer_numerator: int = Field(ge=0, strict=True)
    offer_rate: float | None = None
    decided_offer_numerator: int = Field(ge=0, strict=True)
    decided_offer_denominator: int = Field(ge=0, strict=True)
    decided_offer_ratio: float | None = None
    groups: list[StatGroup] = Field(default_factory=list)
    sample_note: str | None = None


class DeletionImpact(Contract):
    job_id: UUID
    job_revisions: int = 0
    applications: int = 0
    attempts: int = 0
    events: int = 0
    reminders: int = 0
    company_notes: int = 0
    preserved_reports: int = 0
    preserved_variants: int = 0
    preserved_kits: int = 0
    preserved_sessions: int = 0
    recommended_action: Literal["archive", "delete"] = "archive"
