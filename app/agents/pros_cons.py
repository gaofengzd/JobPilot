"""Extract grounded per-job pros and cons from one job description.

The posting is the only source.  The extractor asks the model for a draft whose
``detail`` is copied text, then keeps a point only when that text can be located
in the JD; evidence locators are derived from the located span instead of being
trusted from the model.  A point that cannot be traced is dropped, never
repaired, because a missing advantage is cheaper than an invented one.
"""

import logging
from uuid import uuid4

from app.agents.jd_analyzer import JobDocument, build_job_document
from app.core.exceptions import JobGroundingError
from app.core.logging import content_fields, log_event
from app.schemas.common import EvidenceRef
from app.schemas.pros_cons import (
    MAX_POINTS_PER_SIDE,
    JobPoint,
    JobProsCons,
    PointDraft,
    ProsConsDraft,
)
from app.utils.resume_files import normalize_text

logger = logging.getLogger("jobpilot")

INSTRUCTION = """Extract the advantages (pros) and drawbacks (cons) that THIS posting states.

Rules:
- Copy `detail` verbatim from the posting, on one line. Keep it short: one clause
  or one sentence. Do not paraphrase, translate, summarise, or merge lines.
- `summary` is a 2-4 word Chinese label for a card. It must restate the detail,
  never add facts such as salary numbers, company size, funding, or reputation.
- pros: what the posting OFFERS the candidate, e.g. 薪资范围, 五险一金, 弹性工作,
  技术栈先进, 培训/晋升通道, 团队规模, 明确的发展路径.
- cons: what the posting requires the candidate to PAY or GIVE UP, e.g. 加班,
  出差/驻场, 值班轮班, 单休, 硬性年限, 学历门槛, 持证要求, 频繁跳槽限制.
- A qualification is not a pro. "有 X 经验的优先", "本科以上", "持有 X 证书" are
  eligibility filters: they filter candidates, they do not benefit them. Never
  put such a line in pros.
- A requirement is not a con by itself. Ordinary duties and skills are neutral.
  Only list a requirement as a con when the posting states a concrete cost
  (long hours, frequent travel, unpaid overtime, on-call rotation, a hard
  degree/tenure bar, mandatory certification at own expense).
- Leave both lists empty when the posting only lists duties and requirements
  with no evaluable advantage or cost. Never invent a point to fill a list.
- At most 6 pros and 6 cons.
"""


class ProsConsExtractor:
    """One model call per posting; grounding and deduplication are deterministic."""

    def __init__(self, llm) -> None:
        self.llm = llm

    def analyze(
        self,
        text: str,
        *,
        job_index: int,
        source_id: str | None = None,
        request_id: str | None = None,
    ) -> JobProsCons:
        if isinstance(job_index, bool) or not isinstance(job_index, int) or job_index < 0:
            raise JobGroundingError("job_index must be a non-negative integer.")
        request_id = request_id or str(uuid4())
        document = build_job_document(
            text,
            source_id=source_id or f"job:{job_index}",
        )
        draft = self.llm.structured(
            ProsConsDraft,
            instruction=INSTRUCTION,
            text=document.prompt_text,
            request_id=request_id,
        )
        return ground_pros_cons(draft, document, job_index=job_index, request_id=request_id)


def ground_pros_cons(
    draft: ProsConsDraft,
    document: JobDocument,
    *,
    job_index: int,
    request_id: str | None = None,
) -> JobProsCons:
    """Keep only points whose detail is an exact span of the posting."""

    dropped: list[tuple[str, str]] = []
    located: dict[str, list[tuple[str, PointDraft, str]]] = {"pros": [], "cons": []}
    for kind in ("pros", "cons"):
        seen: set[str] = set()
        for point in getattr(draft, kind):
            key = normalize_text(point.detail)
            locator = document.locate_quote(point.detail) if key else None
            if locator is None:
                dropped.append((f"{kind}.detail", point.detail))
                continue
            if key in seen:
                continue
            seen.add(key)
            located[kind].append((key, point, locator))

    # A posting sentence the model labelled both ways is not an evaluation the
    # user can act on, so it is dropped from both sides instead of picking one.
    contested = {key for key, _, _ in located["pros"]} & {key for key, _, _ in located["cons"]}
    kept: dict[str, list[JobPoint]] = {"pros": [], "cons": []}
    for kind in ("pros", "cons"):
        for key, point, locator in located[kind]:
            if key in contested:
                dropped.append((f"{kind}.contradiction", point.detail))
                continue
            if len(kept[kind]) >= MAX_POINTS_PER_SIDE:
                dropped.append((f"{kind}.over_limit", point.detail))
                continue
            kept[kind].append(_job_point(point, document, locator=locator))

    if dropped:
        log_event(
            logger,
            "pros_cons.grounding.dropped",
            level=logging.WARNING,
            request_id=request_id,
            node="analyze_pros_cons",
            status="filtered",
            job_index=job_index,
            grounding_issue="untraceable_point",
            unsupported_count=len(dropped),
            unsupported_fields=sorted({field for field, _ in dropped}),
            **content_fields(
                [{"field": field, "value": value} for field, value in dropped],
                prefix="unsupported",
                capture=None,
            ),
        )
    return JobProsCons(job_index=job_index, pros=kept["pros"], cons=kept["cons"])


def _job_point(point: PointDraft, document: JobDocument, *, locator: str) -> JobPoint:
    return JobPoint(
        summary=point.summary,
        detail=point.detail,
        evidence=[
            EvidenceRef(source_id=document.source_id, quote=point.detail, locator=locator),
        ],
    )
