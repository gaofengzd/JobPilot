"""Per-job advantages and drawbacks, each traceable to the posting text.

Pros and cons deliberately live outside :class:`~app.schemas.job.JobProfile`:
the JD extractor grounds every ``JobProfile`` field against the raw text, so a
UI-facing label such as "加班强度大" would be rejected there.  Here the model
returns a draft whose ``detail`` must be a verbatim JD span, and the agent
derives the stored evidence from that span.  Nothing in this module may be
populated from outside the JD.
"""

from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from app.schemas.common import Contract, EvidenceRef, NonEmptyText, NonNegativeInt

# A label for the list view, not a claim: it is short enough to sit on a card.
SummaryText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=40),
]

# Enough to characterise a posting, few enough to stay scannable on a card.
MAX_POINTS_PER_SIDE = 6


class PointDraft(Contract):
    """One candidate point as the model proposes it, before grounding."""

    summary: SummaryText = Field(
        description="Short label, e.g. '五险一金' or '需 5 年经验'. Never a new fact.",
    )
    detail: NonEmptyText = Field(
        description="Verbatim sentence copied from the JD that supports the label.",
    )


class ProsConsDraft(Contract):
    """Model-facing shape: ``detail`` is copied text, so it can be verified."""

    pros: list[PointDraft] = Field(default_factory=list)
    cons: list[PointDraft] = Field(default_factory=list)


class JobPoint(Contract):
    """One grounded advantage or drawback of a single posting."""

    summary: SummaryText
    detail: NonEmptyText = Field(description="Verbatim JD sentence, verified by the agent.")
    evidence: list[EvidenceRef] = Field(min_length=1)


class JobProsCons(Contract):
    job_index: NonNegativeInt
    pros: list[JobPoint] = Field(default_factory=list, max_length=MAX_POINTS_PER_SIDE)
    cons: list[JobPoint] = Field(default_factory=list, max_length=MAX_POINTS_PER_SIDE)

    @model_validator(mode="after")
    def jd_spans_are_labelled_once(self) -> Self:
        """The same JD sentence may not be sold as both a pro and a con."""

        def key(point: JobPoint) -> str:
            return " ".join(point.detail.split()).casefold()

        pros = [key(point) for point in self.pros]
        cons = [key(point) for point in self.cons]
        for kind, keys in (("pros", pros), ("cons", cons)):
            if len(set(keys)) != len(keys):
                raise ValueError(f"{kind} must not repeat the same JD sentence")
        if set(pros) & set(cons):
            raise ValueError("A JD sentence cannot be both a pro and a con")
        return self
