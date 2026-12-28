"""Job-tailored resume variants: document model, review changes and versioning.

A variant is derived from a saved analysis (``run_id + job_index``) and the
resume version in use at that time.  The document is organised as
``sections -> entries -> bullets``; each level carries a stable ID and an
explicit display order.  Only bullets are editable: an entry's protected
identity fields (company, school, dates, title) are frozen by the service and
never exposed as reviewable changes.

Nothing here changes scoring or the original resume; a variant is a separate
finalised document.
"""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import Contract, EvidenceRef, NonEmptyText, NonNegativeInt

VariantState = Literal["draft", "approved", "archived"]
GenerationMode = Literal["local", "assisted"]
TemplateId = Literal["general", "tech-first"]
ChangeDecision = Literal["pending", "accepted", "rejected", "edited"]


class ResumeBullet(Contract):
    bullet_id: str
    order: int = Field(ge=0, strict=True)
    text: NonEmptyText
    locator: str | None = None


class ResumeEntry(Contract):
    entry_id: str
    order: int = Field(ge=0, strict=True)
    kind: Literal["summary", "experience", "project", "education", "skill"]
    heading: NonEmptyText
    protected: dict[str, str] = Field(default_factory=dict)
    bullets: list[ResumeBullet] = Field(default_factory=list)
    hidden: bool = False


class ResumeSection(Contract):
    section_id: str
    title: NonEmptyText
    order: int = Field(ge=0, strict=True)
    entries: list[ResumeEntry] = Field(default_factory=list)


class ResumeDocument(Contract):
    sections: list[ResumeSection] = Field(default_factory=list)


class GuardResult(Contract):
    verdict: Literal["pass", "block", "needs_confirmation"]
    reasons: list[str] = Field(default_factory=list)


class VariantChange(Contract):
    change_id: str
    entry_id: str
    bullet_id: str
    before: NonEmptyText
    after: NonEmptyText
    reason: NonEmptyText
    evidence: list[EvidenceRef] = Field(default_factory=list)
    guard: GuardResult
    decision: ChangeDecision = "pending"
    edited_text: str | None = None
    source_text: str | None = None
    source_digest: str | None = None
    source_locator: str | None = None
    rule_version: str | None = None
    confirmation_digest: str | None = None


class FactRef(Contract):
    fact_id: UUID
    revision: int = Field(ge=1, strict=True)


class ResumeVariant(Contract):
    id: UUID
    parent_id: UUID | None = None
    run_id: UUID
    job_index: NonNegativeInt
    job_id: UUID
    resume_id: UUID
    jd_digest: str
    source_digest: str
    state: VariantState
    revision: int = Field(ge=1, strict=True)
    created_at: str
    finalized_at: str | None = None


class VariantSummary(ResumeVariant):
    """List view: no document, changes or contact information."""


class VariantDetail(ResumeVariant):
    document: ResumeDocument
    changes: list[VariantChange] = Field(default_factory=list)
    fact_refs: list[FactRef] = Field(default_factory=list)
    template_id: TemplateId = "general"


class VariantCreate(Contract):
    fact_refs: list[FactRef] = Field(default_factory=list, max_length=200)
    template_id: TemplateId = "general"
    generation_mode: GenerationMode = "local"

    @model_validator(mode="after")
    def _unique_facts(self):
        if len(self.fact_refs) != len({(ref.fact_id, ref.revision) for ref in self.fact_refs}):
            raise ValueError("事实引用不能重复")
        return self


ChangeOp = Literal["accept", "accept_edited", "reject", "edit", "reorder", "hide", "restore"]


class VariantOperation(Contract):
    op: ChangeOp
    change_id: str | None = None
    entry_id: str | None = None
    order: int | None = Field(default=None, ge=0, strict=True)
    edited_text: str | None = Field(default=None, max_length=5000)
    confirm: bool = False

    @model_validator(mode="after")
    def _target(self):
        if self.op in ("reorder", "hide", "restore") and not self.entry_id:
            raise ValueError("排序/隐藏/恢复操作需要 entry_id")
        if self.op in ("accept", "accept_edited", "reject", "edit") and not self.change_id:
            raise ValueError("审核操作需要 change_id")
        if self.op == "edit" and self.edited_text is None:
            raise ValueError("编辑操作需要 edited_text")
        return self


class VariantPatch(Contract):
    expected_revision: int = Field(ge=1, strict=True)
    operations: list[VariantOperation] = Field(min_length=1, max_length=500)


class VariantApproval(Contract):
    expected_revision: int | None = Field(default=None, ge=1, strict=True)
