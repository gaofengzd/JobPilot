"""Personal dossier contracts: profile preferences, project facts, answer memory.

These are additive, single-user, local-only contracts.  They are independent of
``FinalReport`` / ``MatchResult``: nothing here changes scoring, and personal
material is never fed to the model unless the user explicitly confirms a fact
for a specific generation request.
"""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import Contract, EvidenceRef, NonEmptyText
from app.schemas.workbench import Preferences

FactKind = Literal["project", "experience", "education", "skill", "achievement"]
FactState = Literal["pending", "confirmed", "revoked"]
FactSourceType = Literal["resume", "material", "manual"]
AnswerScope = Literal["job", "company", "general"]
AnswerState = Literal["active", "revoked"]
Sensitivity = Literal["normal", "sensitive"]


class ContactInfo(Contract):
    """Free-form contact fields.  Kept out of model payloads and export logs."""

    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=200)
    wechat: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=100)


class UserProfile(Contract):
    revision: int = Field(default=0, ge=0, strict=True)
    preferences: Preferences = Field(default_factory=Preferences)
    contact: ContactInfo = Field(default_factory=ContactInfo)
    target_roles: list[str] = Field(default_factory=list)
    updated_at: str | None = None


class ProfileUpdate(Contract):
    expected_revision: int = Field(ge=0, strict=True)
    preferences: Preferences = Field(default_factory=Preferences)
    contact: ContactInfo = Field(default_factory=ContactInfo)
    target_roles: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _roles_unique(self):
        if len(self.target_roles) != len(set(self.target_roles)):
            raise ValueError("目标方向不能重复")
        return self


class FactContent(Contract):
    """One fact expresses one thing: role, time, tech and results; gaps stay empty."""

    summary: NonEmptyText = Field(max_length=500)
    role: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=120)
    end_date: str | None = Field(default=None, max_length=120)
    technologies: list[str] = Field(default_factory=list, max_length=200)
    results: list[str] = Field(default_factory=list, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class FactDraft(Contract):
    """Client input to create a fact.  Manual facts never cite resume/material."""

    kind: FactKind
    group_id: NonEmptyText = Field(max_length=200)
    content: FactContent
    source_type: FactSourceType = "manual"
    resume_id: UUID | None = None
    material_id: UUID | None = None
    evidence: EvidenceRef | None = None

    @model_validator(mode="after")
    def _source_fields(self):
        if self.source_type == "resume" and self.resume_id is None:
            raise ValueError("简历来源的事实需要 resume_id")
        if self.source_type == "material" and self.material_id is None:
            raise ValueError("材料来源的事实需要 material_id")
        if self.source_type == "manual" and (
            self.resume_id is not None or self.material_id is not None
        ):
            raise ValueError("手工补充的事实不能伪造简历或材料引用")
        return self


class FactRevision(Contract):
    fact_id: UUID
    revision: int = Field(ge=1, strict=True)
    content: FactContent
    source_type: FactSourceType
    resume_id: UUID | None = None
    material_id: UUID | None = None
    evidence: EvidenceRef | None = None
    state: FactState
    confirmed_at: str | None = None


class Fact(Contract):
    id: UUID
    kind: FactKind
    group_id: str
    active_revision: int
    archived_at: str | None = None
    current: FactRevision
    revisions: list[FactRevision] = Field(default_factory=list)


class FactCandidate(Contract):
    """Deterministic candidate derived from a saved report; needs confirmation."""

    kind: FactKind
    group_id: str
    content: FactContent
    source_type: FactSourceType
    resume_id: UUID | None = None
    material_id: UUID | None = None
    evidence: EvidenceRef | None = None
    provenance: str = ""


class FactUpdate(Contract):
    expected_revision: int = Field(ge=0, strict=True)
    content: FactContent


class AnswerEntry(Contract):
    id: UUID
    question_key: str
    question: str
    answer: str
    scope: AnswerScope
    scope_ref: str | None = None
    sensitivity: Sensitivity = "normal"
    state: AnswerState
    revision: int = Field(ge=1, strict=True)
    valid_until: date | None = None
    updated_at: str


class AnswerDraft(Contract):
    question: NonEmptyText = Field(max_length=500)
    answer: NonEmptyText = Field(max_length=5000)
    scope: AnswerScope = "general"
    scope_ref: str | None = Field(default=None, max_length=200)
    sensitivity: Sensitivity = "normal"
    valid_until: date | None = None

    @model_validator(mode="after")
    def _scope_ref_required(self):
        if self.scope in ("job", "company") and not self.scope_ref:
            raise ValueError("岗位或公司范围的回答需要 scope_ref")
        if self.scope == "general" and self.scope_ref:
            raise ValueError("通用回答不应绑定 scope_ref")
        return self


class AnswerUpdate(Contract):
    answer: str = Field(max_length=5000)
    sensitivity: Sensitivity = "normal"
    valid_until: date | None = None


class AnswerResolveRequest(Contract):
    question: NonEmptyText = Field(max_length=500)
    job_id: UUID | None = None
    company: str | None = Field(default=None, max_length=240)


class AnswerResolution(Contract):
    status: Literal["resolved", "needs_confirmation", "missing"]
    question: str
    answer: AnswerEntry | None = None
    reason: str | None = None
