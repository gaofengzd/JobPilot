"""Job processing order buckets and ordering (R11.1)."""

from datetime import date
from uuid import uuid4

from app.business.priority import compute_priorities
from app.schemas.job import JobProfile
from app.schemas.library import LibraryJob, SavedRun
from app.schemas.match import MatchResult
from app.schemas.report import FinalReport
from app.schemas.workbench import ApplicationRecord, ConditionResult


def _job(index: int, interest="pending"):
    return LibraryJob(
        id=uuid4(),
        text=f"JD {index}",
        source=None,
        title=None,
        company=None,
        city=None,
        interest=interest,
        note="",
        card_label=None,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


def _match(index: int, score: float):
    return MatchResult(
        job_index=index,
        required_skill_coverage=0.0,
        preferred_skill_coverage=0.0,
        project_similarity=0.5,
        project_similarity_available=True,
        score=score,
    )


def _conflict(key="city", status="conflict", detail="出勤冲突"):
    return ConditionResult(key=key, status=status, detail=detail)


def _run(interests=("pending", "pending", "pending"), errors=None, conditions=None):
    jobs = [_job(i, interest) for i, interest in enumerate(interests)]
    profiles = [
        JobProfile(job_index=i, title=f"岗位 {i}") for i in range(3) if i not in (errors or {})
    ]
    matches = [_match(i, 90 - i * 10) for i in range(3) if i not in (errors or {})]
    report = FinalReport(
        request_id="r",
        status="partial",
        job_profiles=profiles,
        match_results=matches,
        job_errors=errors or {},
    )
    return SavedRun(
        id=uuid4(),
        resume_id=uuid4(),
        resume_name="CV-A",
        created_at="2026-01-01T00:00:00Z",
        job_count=len(jobs),
        status="partial",
        jobs=jobs,
        report=report,
        conditions=conditions or {},
    )


def _app(run: SavedRun, index: int, stage="ready", deadline=None):
    return ApplicationRecord(
        job_id=run.jobs[index].id, stage=stage, deadline=deadline, note="", updated_at=""
    )


def test_bucket_assignment():
    run = _run(
        conditions={0: [_conflict()]},
        errors={2: "解析失败"},
    )
    apps = [_app(run, 0, stage="applied")]
    result = {p.job_index: p for p in compute_priorities(run, apps, today=date(2026, 1, 1))}
    assert result[0].bucket == "followup"
    assert result[1].bucket == "ready"
    assert result[2].bucket == "needs_info"


def test_conflict_keeps_original_score():
    run = _run(conditions={0: [_conflict()]})
    result = {p.job_index: p for p in compute_priorities(run, [], today=date(2026, 1, 1))}
    assert result[0].bucket == "conflict"
    assert result[0].score == 90  # high score is not overwritten


def test_sort_within_ready():
    run = _run(interests=("pending", "interested", "interested"))
    apps = [
        _app(run, 0, deadline="2026-06-01"),
        _app(run, 1, deadline="2026-02-01"),
    ]
    result = compute_priorities(run, apps, today=date(2026, 1, 1))
    ready = [p.job_index for p in result if p.bucket == "ready"]
    # interested first, then nearer deadline, unknown date last, pending last.
    assert ready == [1, 2, 0]


def test_past_deadline_marked_separately():
    run = _run(interests=("interested",))
    apps = [_app(run, 0, deadline="2025-12-01")]
    result = compute_priorities(run, apps, today=date(2026, 1, 1))[0]
    assert result.deadline_status == "past"


def test_unknown_condition_goes_to_confirm():
    run = _run(conditions={0: [_conflict(status="unknown", detail="请确认到岗")]})
    result = {p.job_index: p for p in compute_priorities(run, [], today=date(2026, 1, 1))}
    assert result[0].bucket == "confirm"


def test_priority_uses_explicit_bucket_order_and_injected_clock():
    from datetime import datetime

    run = _run(conditions={0: [_conflict()]}, errors={2: "broken"})
    apps = [_app(run, 0, stage="applied")]
    now = datetime.fromisoformat("2026-12-28T12:00:00+08:00")
    result = compute_priorities(run, apps, today=date(2026, 1, 1), now=now)
    assert [item.bucket for item in result] == ["ready", "needs_info", "followup"]
    assert all(item.evaluated_at == now.isoformat() for item in result)
