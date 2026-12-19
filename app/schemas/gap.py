"""Gaps are supported by JD evidence, not invented candidate facts."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import Contract, EvidenceRef, NonEmptyText, NonNegativeInt

SKILL_EXPLANATION_BATCH_SIZE = 8
SkillDefinitionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]


class SkillExplanationItem(Contract):
    skill: NonEmptyText = Field(max_length=120)
    jd_context: str = Field(default="", max_length=400)


class SkillExplanationInput(Contract):
    items: list[SkillExplanationItem] = Field(min_length=1, max_length=SKILL_EXPLANATION_BATCH_SIZE)


class IndexedSkillDefinition(Contract):
    index: NonNegativeInt = Field(lt=SKILL_EXPLANATION_BATCH_SIZE)
    definition: SkillDefinitionText | None = None


class SkillDefinitionDraft(Contract):
    definitions: list[IndexedSkillDefinition] = Field(max_length=SKILL_EXPLANATION_BATCH_SIZE)


class SkillExplanationResult(Contract):
    definitions: list[SkillDefinitionText | None] = Field(max_length=SKILL_EXPLANATION_BATCH_SIZE)


class SkillGap(Contract):
    skill: NonEmptyText
    requirement_type: Literal["required", "preferred"]
    reason: NonEmptyText
    evidence_status: Literal["not_mentioned", "insufficient"]
    jd_evidence: list[EvidenceRef] = Field(min_length=1)
    priority: int = Field(ge=1, le=3, strict=True)
