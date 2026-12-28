"""Job-tailored application materials: priorities, ATS review and kits (R11).

Everything here is additive and independent of ``FinalReport`` / ``MatchResult``.
Priority buckets, ATS diagnostics and material drafts are deterministic Python;
only the explicitly opted-in ``assisted`` writing may call a model, and even then
it only rewrites already-confirmed, sendable facts.
"""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import Contract, NonEmptyText, NonNegativeInt
from app.schemas.resume_variant import FactRef

PriorityBucket = Literal["followup", "conflict", "needs_info", "confirm", "ready"]
AtsStatus = Literal["pass", "warn", "unknown"]
ChannelKind = Literal["greeting", "email", "cover_letter", "qa"]
KitItemStatus = Literal["ready", "needs_confirmation", "failed"]
KitState = Literal["draft", "approved"]
KitMode = Literal["local", "assisted"]


class JobPriority(Contract):
    job_index: NonNegativeInt
    bucket: PriorityBucket
    reasons: list[str] = Field(default_factory=list)
    next_action: str
    interested: bool = False
    deadline: str | None = None
    deadline_status: Literal["past", "upcoming", "unknown"] = "unknown"
    score: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    evaluated_at: str


class AtsCheck(Contract):
    check_id: str
    status: AtsStatus
    message: NonEmptyText
    evidence: str = ""


class AtsComparisonItem(Contract):
    check_id: str
    original_status: AtsStatus
    selected_status: AtsStatus
    original_detail: str = ""
    selected_detail: str = ""


class AtsReview(Contract):
    variant_id: UUID
    variant_revision: int = Field(ge=1, strict=True)
    job_id: UUID
    job_title: str
    version: str
    checks: list[AtsCheck] = Field(default_factory=list)
    comparison: list[AtsComparisonItem] = Field(default_factory=list)


class AnswerRef(Contract):
    answer_id: UUID
    revision: int = Field(ge=1, strict=True)


class KitCreate(Contract):
    variant_id: UUID | None = None
    variant_revision: int | None = Field(default=None, ge=1, strict=True)
    channels: list[ChannelKind] = Field(min_length=1, max_length=4)
    selected_answer_ids: list[UUID] = Field(default_factory=list, max_length=50)
    answer_refs: list[AnswerRef] = Field(default_factory=list, max_length=50)
    selected_fact_refs: list[FactRef] = Field(default_factory=list, max_length=200)
    send_fact_refs: list[FactRef] = Field(default_factory=list, max_length=200)
    model_authorized: bool = False
    operation_id: str | None = Field(default=None, max_length=200)
    questions: list[NonEmptyText] = Field(default_factory=list, max_length=50)
    mode: KitMode = "local"

    @model_validator(mode="after")
    def _variant_consistency(self):
        if (self.variant_id is None) != (self.variant_revision is None):
            raise ValueError("variant_id 与 variant_revision 必须同时提供")
        if len(self.channels) != len(set(self.channels)):
            raise ValueError("渠道不能重复")
        if len(self.selected_fact_refs) != len(
            {(ref.fact_id, ref.revision) for ref in self.selected_fact_refs}
        ):
            raise ValueError("事实引用不能重复")
        return self


class KitItem(Contract):
    item_id: str
    kind: ChannelKind
    body: str
    fact_refs: list[FactRef] = Field(default_factory=list)
    answer_refs: list[AnswerRef] = Field(default_factory=list)
    question: str | None = None
    status: KitItemStatus
    needs_confirmation: list[str] = Field(default_factory=list)
    revision: int = Field(ge=1, strict=True)


class ApplicationKit(Contract):
    id: UUID
    run_id: UUID
    job_index: NonNegativeInt
    job_id: UUID
    variant_id: UUID | None = None
    variant_revision: int | None = None
    revision: int = Field(ge=1, strict=True)
    state: KitState
    created_at: str
    requested_mode: KitMode = "local"
    effective_mode: KitMode = "local"
    degraded_reason: str | None = None
    selected_item_ids: list[str] = Field(default_factory=list)
    items: list[KitItem] = Field(default_factory=list)


class KitItemPatch(Contract):
    expected_revision: int = Field(ge=1, strict=True)
    body: str = Field(max_length=20000)
    confirm: bool = False


class KitApproval(Contract):
    expected_revision: int | None = Field(default=None, ge=1, strict=True)
    selected_item_ids: list[str] | None = None


class KitExportManifest(Contract):
    kit_id: UUID
    job_title: str
    variant_id: UUID | None = None
    variant_revision: int | None = None
    items: list[str] = Field(default_factory=list)


class OperationStatus(Contract):
    operation_id: str
    operation_type: str
    state: str
    resource_id: UUID | None = None
    created_at: str
