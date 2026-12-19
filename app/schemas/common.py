"""Shared contracts; no dependency on workflow or infrastructure."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
NonNegativeInt = Annotated[int, Field(ge=0, strict=True)]
Ratio = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]

# A posting link is typed by the user, never extracted from JD text, so it is a
# plain string that only has to look like an absolute http(s) URL.
HttpLink = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2048, pattern=r"^https?://"),
]

# Upper bound shared by the transport contracts and ``Settings.max_jobs`` so a
# request can never carry more JD text than the one-shot workflow is designed to
# analyse.  It is a personal-tool ceiling, not a throughput target.
MAX_JOBS_PER_REQUEST = 50


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class EvidenceRef(Contract):
    source_id: NonEmptyText
    quote: NonEmptyText
    locator: NonEmptyText
