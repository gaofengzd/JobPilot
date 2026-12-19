"""A job retains its original input index."""

from typing import Self

from pydantic import Field, model_validator

from app.schemas.common import Contract, EvidenceRef, HttpLink, NonEmptyText, NonNegativeInt


class JobProfileFields(Contract):
    """JD-derived facts, shared by the extraction draft and the stored profile.

    Every field here is extracted from the posting and therefore takes part in
    JD grounding.  Fields that come from outside the posting (``job_index``,
    ``source_url``) live on the concrete classes instead.
    """

    title: NonEmptyText
    company: NonEmptyText | None = None
    required_skills: list[NonEmptyText] = Field(
        default_factory=list,
        description=(
            "Atomic skill names the JD requires: a tool, technology, language, "
            "method, or standard such as Jmeter, LoadRunner, Postman, or Python. "
            "One entry per skill, copied verbatim from the JD. Never put a whole "
            "requirement clause here, never a standard number on its own, and "
            "never a sentence that reports what the candidate can do."
        ),
    )
    preferred_skills: list[NonEmptyText] = Field(
        default_factory=list,
        description=(
            "Atomic skill names the JD marks as a plus, using the same one name "
            "per entry rule as required_skills."
        ),
    )
    responsibilities: list[NonEmptyText] = Field(
        default_factory=list,
        description=(
            "What the job does, copied verbatim from the JD. Requirement clauses "
            "that describe an ability belong here, not in the skill lists."
        ),
    )
    education_requirement: NonEmptyText | None = None
    experience_requirement: NonEmptyText | None = None
    keywords: list[NonEmptyText] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def distinct_requirements(self) -> Self:
        required = [s.casefold() for s in self.required_skills]
        preferred = [s.casefold() for s in self.preferred_skills]
        if len(set(required)) != len(required) or len(set(preferred)) != len(preferred):
            raise ValueError("Duplicate skills must be normalized before validation")
        if set(required) & set(preferred):
            raise ValueError("Required and preferred skills must be disjoint")
        return self


class JobProfileDraft(JobProfileFields):
    """The schema handed to the extractor: JD facts only.

    ``source_url`` is deliberately absent.  A tool-calling model asked for that
    field fills it with a placeholder such as the *string* ``"null"``, which then
    fails URL validation and costs an entire posting; provenance is never a
    question the model should be asked.  ``app/agents/jd_analyzer.py`` converts a
    draft into a :class:`JobProfile` and attaches the user-supplied link.
    """

    title: NonEmptyText | None = Field(
        default=None, description="Exact job title in the JD, or null when there is no clear title."
    )
    job_index: NonNegativeInt


class JobProfile(JobProfileFields):
    job_index: NonNegativeInt
    source_url: HttpLink | None = Field(
        default=None,
        description=(
            "Posting URL supplied by the user at import time. It is passed through "
            "verbatim and is never derived from JD text, so it takes no part in "
            "JD grounding."
        ),
    )
