"""Deterministic application statistics with the R12.8 acceptance example (R12.8)."""

from datetime import datetime, timezone
from uuid import uuid4

from app.business.application_stats import compute_stats
from app.schemas.library import LibraryJob
from app.schemas.tracking import ApplicationEvent, Attempt

FROM = datetime(2026, 1, 1, tzinfo=timezone.utc)
TO = datetime(2026, 2, 1, tzinfo=timezone.utc)


def _job(title="岗位", company="公司"):
    return LibraryJob(
        id=uuid4(),
        text=f"JD：{title}",
        source=None,
        title=title,
        company=company,
        city=None,
        interest="pending",
        note="",
        card_label=None,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


def _attempt(job, channel=None):
    return Attempt(
        id=uuid4(),
        job_id=job.id,
        ordinal=1,
        variant_id=None,
        variant_revision=None,
        kit_id=None,
        applied_at=None,
        channel=channel,
        outcome=None,
        closed_at=None,
        revision=1,
    )


def _event(attempt, kind, occurred_at):
    return ApplicationEvent(
        id=uuid4(),
        attempt_id=attempt.id,
        kind=kind,
        occurred_at=occurred_at,
        recorded_at=occurred_at,
        source="manual",
        effective_stage="applied",
        note="",
    )


def _scenario():
    job_a, job_b, job_c, job_d, job_e = (
        _job("后端", "甲公司"),
        _job("前端", "乙公司"),
        _job("数据", "丙公司"),
        _job("算法", "丁公司"),
        _job("测试", "戊公司"),
    )
    a, b, c, d, e = (
        _attempt(job_a, "Boss直聘"),
        _attempt(job_b, "Boss直聘"),
        _attempt(job_c, "官网"),
        _attempt(job_d, "猎头"),
        _attempt(job_e),
    )
    events = [
        _event(a, "submitted", "2026-01-05T09:00:00Z"),
        _event(a, "interview", "2026-01-10T09:00:00Z"),
        _event(a, "interview", "2026-01-12T09:00:00Z"),
        _event(a, "offer", "2026-01-15T09:00:00Z"),
        _event(b, "submitted", "2026-01-06T09:00:00Z"),
        _event(b, "rejected", "2026-01-13T09:00:00Z"),
        _event(c, "submitted", "2026-01-07T09:00:00Z"),
        _event(d, "submitted", "2026-01-08T09:00:00Z"),
        _event(d, "withdrawn", "2026-01-14T09:00:00Z"),
        # 旧记录无投递日期，仅 legacy_snapshot。
        _event(e, "legacy_snapshot", "2026-01-02T09:00:00Z"),
    ]
    jobs = [job_a, job_b, job_c, job_d, job_e]
    attempts = [a, b, c, d, e]
    return attempts, events, jobs


def test_acceptance_fixed_counts():
    attempts, events, jobs = _scenario()
    result = compute_stats(attempts, events, jobs, from_=FROM, to=TO)
    assert result.included == 4
    assert result.unknown_date == 1
    assert result.distinct_jobs == 4
    assert result.pending == 1
    assert result.feedback_numerator == 2
    assert result.feedback_rate == 0.5
    assert result.interview_numerator == 1
    assert result.interview_rate == 0.25
    assert result.offer_numerator == 1
    assert result.offer_rate == 0.25
    assert result.decided_offer_numerator == 1
    assert result.decided_offer_denominator == 2
    assert result.decided_offer_ratio == 0.5


def test_auto_receipt_not_feedback():
    # 自动收件回执不是人工确认反馈：只投递、无任何反馈事件 → 反馈为零。
    job = _job()
    attempt = _attempt(job)
    events = [_event(attempt, "submitted", "2026-01-05T09:00:00Z")]
    result = compute_stats([attempt], events, [job], from_=FROM, to=TO)
    assert result.included == 1
    assert result.feedback_numerator == 0
    assert result.feedback_rate == 0.0


def test_empty_denominators_return_none():
    result = compute_stats([], [], [], from_=FROM, to=TO)
    assert result.included == 0
    assert result.feedback_rate is None
    assert result.offer_rate is None
    assert result.decided_offer_ratio is None


def test_small_sample_group_hidden():
    attempts, events, jobs = _scenario()
    result = compute_stats(attempts, events, jobs, from_=FROM, to=TO, group_by="channel")
    assert all(group.small_sample for group in result.groups)
    # 后端保留计数，即使页面隐藏比率。
    boss = next(group for group in result.groups if group.key == "Boss直聘")
    assert boss.count == 2
