"""Deterministic application statistics (R12.8)."""

from __future__ import annotations

from datetime import datetime

from app.business.application_state import CLOSING_KINDS, effective_events
from app.schemas.library import LibraryJob
from app.schemas.tracking import (
    FEEDBACK_KINDS,
    ApplicationEvent,
    ApplicationStats,
    Attempt,
    StatGroup,
)
from app.services.tracking import parse_dt

SMALL_SAMPLE_THRESHOLD = 5


def _ratio(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


def compute_stats(
    attempts: list[Attempt],
    events: list[ApplicationEvent],
    jobs: list[LibraryJob],
    *,
    from_: datetime,
    to: datetime,
    group_by: str = "channel",
    cutoff: datetime | None = None,
) -> ApplicationStats:
    observed_cutoff = cutoff or min(to, datetime.now(to.tzinfo))
    events = [
        event
        for event in effective_events(events)
        if parse_dt(event.occurred_at) <= observed_cutoff
    ]
    events_by_attempt: dict[str, list[ApplicationEvent]] = {}
    for event in events:
        events_by_attempt.setdefault(str(event.attempt_id), []).append(event)

    submitted: dict[str, str] = {}  # attempt_id -> applied datetime iso
    for attempt in attempts:
        for event in events_by_attempt.get(str(attempt.id), []):
            if event.kind == "submitted":
                submitted[str(attempt.id)] = event.occurred_at
                break

    included: list[Attempt] = []
    unknown_date = 0
    for attempt in attempts:
        if str(attempt.id) in submitted:
            if _in_range(submitted[str(attempt.id)], from_, to):
                included.append(attempt)
        elif _legacy_applied(events_by_attempt.get(str(attempt.id), [])):
            unknown_date += 1

    job_by_id = {str(job.id): job for job in jobs}

    def feedback_count(attempt: Attempt) -> bool:
        kinds = {event.kind for event in events_by_attempt.get(str(attempt.id), [])}
        return bool(kinds & FEEDBACK_KINDS)

    def has_event(attempt: Attempt, kind: str) -> bool:
        return any(event.kind == kind for event in events_by_attempt.get(str(attempt.id), []))

    feedback = sum(1 for attempt in included if feedback_count(attempt))
    interview = sum(1 for attempt in included if has_event(attempt, "interview"))
    offer = sum(1 for attempt in included if has_event(attempt, "offer"))
    rejected = sum(1 for attempt in included if has_event(attempt, "rejected"))

    def closed(attempt: Attempt) -> bool:
        return any(
            event.kind in CLOSING_KINDS for event in events_by_attempt.get(str(attempt.id), [])
        )

    pending = sum(1 for attempt in included if not closed(attempt))

    distinct_jobs = len({str(attempt.job_id) for attempt in included})

    groups = _build_groups(included, events_by_attempt, job_by_id, group_by, feedback_count)

    return ApplicationStats(
        from_=from_.isoformat(),
        to=to.isoformat(),
        cutoff=observed_cutoff.isoformat(),
        included=len(included),
        unknown_date=unknown_date,
        distinct_jobs=distinct_jobs,
        pending=pending,
        feedback_numerator=feedback,
        feedback_rate=_ratio(feedback, len(included)),
        interview_numerator=interview,
        interview_rate=_ratio(interview, len(included)),
        offer_numerator=offer,
        offer_rate=_ratio(offer, len(included)),
        decided_offer_numerator=offer,
        decided_offer_denominator=offer + rejected,
        decided_offer_ratio=_ratio(offer, offer + rejected),
        groups=groups,
        sample_note=("仅按用户确认的投递轮次与事件统计；自动收件回执与本人催问不计入反馈。"),
    )


def _in_range(value: str, from_: datetime, to: datetime) -> bool:
    try:
        parsed = parse_dt(value)
    except ValueError:
        return False
    return from_ <= parsed < to


def _legacy_applied(events: list[ApplicationEvent]) -> bool:
    return any(event.kind == "legacy_snapshot" for event in events) and not any(
        event.kind == "submitted" for event in events
    )


def _build_groups(
    included: list[Attempt],
    events_by_attempt: dict[str, list[ApplicationEvent]],
    job_by_id: dict[str, LibraryJob],
    group_by: str,
    feedback_count,
) -> list[StatGroup]:
    def key_of(attempt: Attempt) -> str:
        if group_by == "variant":
            return str(attempt.variant_id) if attempt.variant_id else "未绑定"
        if group_by == "role":
            job = job_by_id.get(str(attempt.job_id))
            return job.title if job and job.title else "未命名岗位"
        return attempt.channel or "未记录渠道"

    buckets: dict[str, list[Attempt]] = {}
    for attempt in included:
        buckets.setdefault(key_of(attempt), []).append(attempt)

    groups: list[StatGroup] = []
    for key in sorted(buckets):
        members = buckets[key]
        numerator = sum(1 for attempt in members if feedback_count(attempt))
        groups.append(
            StatGroup(
                key=key,
                count=len(members),
                numerator=numerator,
                denominator=len(members),
                ratio=_ratio(numerator, len(members)),
                small_sample=len(members) < SMALL_SAMPLE_THRESHOLD,
            )
        )
    return groups
