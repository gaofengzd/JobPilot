"""Deterministic job processing order (R11.1).

No model and no score change: a priority bucket is computed from the saved
analysis, its hard conditions and the current application board.  The original
match score is kept as a label only; a conflict never overwrites it.
"""

from __future__ import annotations

from datetime import date, datetime

from app.schemas.application_kit import JobPriority, PriorityBucket
from app.schemas.library import SavedRun
from app.schemas.workbench import ApplicationRecord

FOLLOWUP_STAGES = {"applied", "interview", "closed"}
BUCKET_ORDER = {"ready": 0, "confirm": 1, "needs_info": 2, "conflict": 3, "followup": 4}


def _bucket_for(
    job_index: int, run: SavedRun, app: ApplicationRecord | None
) -> tuple[PriorityBucket, list[str]]:
    """Assign a bucket from already-available deterministic facts."""
    if app is not None and app.stage in FOLLOWUP_STAGES:
        return "followup", [f"该岗位已进入 {app.stage}，转跟进区"]
    if job_index in run.report.job_errors:
        return "needs_info", ["岗位解析失败，需补充或修正岗位信息"]
    if job_index in run.report.match_errors:
        return "needs_info", ["岗位匹配信息不足，需补充岗位或简历信息"]
    checks = run.conditions.get(job_index, [])
    if any(check.status == "conflict" for check in checks):
        labels = [check.detail for check in checks if check.status == "conflict"]
        return "conflict", ["存在明确硬条件冲突：" + "；".join(labels)]
    if any(check.status == "unknown" for check in checks):
        return "confirm", ["缺少关键条件，待确认后再决定"]
    return "ready", []


def _deadline_key(deadline: str | None, today: date) -> tuple[int, int, int]:
    """Sort deadlines: valid upcoming first, past second, unknown last."""
    if not deadline:
        return (2, 0, 0)
    try:
        day = date.fromisoformat(deadline)
    except ValueError:
        return (2, 0, 0)
    if day < today:
        return (1, 0, 0)
    return (0, (day - today).days, 0)


def compute_priorities(
    run: SavedRun,
    applications: list[ApplicationRecord],
    *,
    today: date | None = None,
    now: datetime | None = None,
) -> list[JobPriority]:
    today = today or date.today()
    evaluated_at = (now or datetime.now().astimezone()).isoformat()
    app_by_job = {app.job_id: app for app in applications}
    scores = {item.job_index: item.score for item in run.report.match_results}
    priorities: list[JobPriority] = []
    for index, job in enumerate(run.jobs):
        bucket, reasons = _bucket_for(index, run, app_by_job.get(job.id))
        deadline = app_by_job[job.id].deadline if job.id in app_by_job else None
        deadline_status: str = "unknown"
        if deadline:
            deadline_status = "past" if deadline < today else "upcoming"
        priorities.append(
            JobPriority(
                job_index=index,
                bucket=bucket,
                reasons=reasons,
                next_action=_next_action(bucket),
                interested=job.interest == "interested",
                deadline=deadline.isoformat() if deadline else None,
                deadline_status=deadline_status,  # type: ignore[arg-type]
                score=scores.get(index),
                evaluated_at=evaluated_at,
            )
        )
    return _sort(priorities, today)


def _next_action(bucket: PriorityBucket) -> str:
    return {
        "followup": "进入跟进区，记录回复与后续动作",
        "conflict": "核对冲突项，确认后再决定是否投递",
        "needs_info": "补充岗位或简历信息后重新分析",
        "confirm": "补足关键条件以确认是否合适",
        "ready": "可准备投递材料",
    }[bucket]


def _sort(priorities: list[JobPriority], today: date) -> list[JobPriority]:
    """Order only within each bucket; followup keeps original order first."""

    def key(item: JobPriority):
        interested = 0 if item.interested else 1
        return (
            BUCKET_ORDER[item.bucket],
            interested,
            _deadline_key(item.deadline, today),
            -(item.score if item.score is not None else -1.0),
            item.job_index,
        )

    return sorted(priorities, key=key)
