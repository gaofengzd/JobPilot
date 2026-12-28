"""Application attempts, events, reminders and legacy projection (R12.1–12.4, 12.7)."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.schemas.library import JobDraft
from app.schemas.tracking import AttemptCreate, EventCreate, ReminderCreate, ReminderPatch
from app.schemas.workbench import ApplicationUpdate
from app.services.library import LibraryStore
from app.services.tracking import TrackingConflict, TrackingError, TrackingStore, parse_dt
from tests.test_api import services


def _store(tmp_path):
    return LibraryStore(tmp_path / "tracking.sqlite3")


def _job(store, title="后端开发", company="甲公司"):
    return store.add_job(JobDraft(text=f"JD：{title}", source=None, title=title, company=company))


def test_legacy_application_becomes_snapshot_event(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    store.update_application(job.id, ApplicationUpdate(stage="interview", note="已约面"))
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate(channel="Boss"))
    timeline = tracking.timeline(job.id)
    snapshots = [event for event in timeline.events if event.kind == "legacy_snapshot"]
    assert len(snapshots) == 1
    assert "已约面" in snapshots[0].note
    # 旧表的 updated_at 不是投递日期，投递时间必须留空等待用户补全。
    assert attempt.applied_at is None


def test_legacy_migration_runs_once(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    store.update_application(job.id, ApplicationUpdate(stage="applied", note=""))
    tracking = TrackingStore(store)
    tracking.create_attempt(job.id, AttemptCreate())
    tracking.create_attempt(job.id, AttemptCreate())  # 第二轮不再迁移
    timeline = tracking.timeline(job.id)
    snapshots = [event for event in timeline.events if event.kind == "legacy_snapshot"]
    assert len(snapshots) == 1


def test_submitted_event_projects_to_legacy_board(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    tracking.add_event(
        attempt.id,
        EventCreate(kind="submitted", occurred_at="2026-01-05T09:00:00Z", expected_revision=1),
    )
    assert store.applications()[0].stage == "applied"
    tracking.add_event(
        attempt.id,
        EventCreate(kind="offer", occurred_at="2026-01-15T09:00:00Z", expected_revision=2),
    )
    assert store.applications()[0].stage == "closed"
    assert tracking.timeline(job.id).attempts[0].outcome == "offer"


def test_idempotent_event_returns_original(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    payload = EventCreate(
        kind="submitted",
        occurred_at="2026-01-05T09:00:00Z",
        expected_revision=1,
        idempotency_key="submit-1",
    )
    first = tracking.add_event(attempt.id, payload)
    second = tracking.add_event(attempt.id, payload)
    assert first.id == second.id
    assert len(tracking.timeline(job.id).events) == 1


def test_idempotent_key_with_different_content_conflicts(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    tracking.add_event(
        attempt.id,
        EventCreate(
            kind="submitted",
            occurred_at="2026-01-05T09:00:00Z",
            expected_revision=1,
            idempotency_key="k",
            note="甲",
        ),
    )
    try:
        tracking.add_event(
            attempt.id,
            EventCreate(
                kind="submitted",
                occurred_at="2026-01-06T09:00:00Z",
                expected_revision=2,
                idempotency_key="k",
                note="乙",
            ),
        )
    except TrackingError:
        pass
    else:
        raise AssertionError("相同幂等键但内容不同应拒绝")


def test_wrong_revision_conflict(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    try:
        tracking.add_event(
            attempt.id,
            EventCreate(kind="submitted", occurred_at="2026-01-05T09:00:00Z", expected_revision=99),
        )
    except TrackingConflict as exc:
        assert exc.current == 1
    else:
        raise AssertionError("错误版本应返回冲突")


def test_corrected_event_preserves_history(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    first = tracking.add_event(
        attempt.id,
        EventCreate(kind="submitted", occurred_at="2026-01-05T09:00:00Z", expected_revision=1),
    )
    tracking.add_event(
        attempt.id,
        EventCreate(
            kind="corrected",
            occurred_at="2026-01-06T09:00:00Z",
            expected_revision=2,
            supersedes_id=first.id,
            note="改用其他简历",
        ),
    )
    timeline = tracking.timeline(job.id)
    kinds = [event.kind for event in timeline.events]
    assert "submitted" in kinds and "corrected" in kinds


def test_reminder_lifecycle(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    reminder = tracking.add_reminder(attempt.id, ReminderCreate(due_at="2026-01-20T09:00:00Z"))
    assert reminder.status == "open"
    done = tracking.patch_reminder(reminder.id, ReminderPatch(expected_revision=1, status="done"))
    assert done.status == "done"
    try:
        tracking.patch_reminder(reminder.id, ReminderPatch(expected_revision=1, status="open"))
    except TrackingConflict:
        pass
    else:
        raise AssertionError("过期版本应返回冲突")


def test_parse_dt_timezones():
    from datetime import timedelta

    assert parse_dt("2026-01-05T09:00:00Z").tzinfo is not None
    # 无时区的时刻按 UTC 解析，偏移为零。
    assert parse_dt("2026-01-05T09:00:00").utcoffset() == timedelta(0)
    assert parse_dt("2026-01-05T09:00:00+08:00").utcoffset() == timedelta(hours=8)


def test_api_attempt_and_reminder(tmp_path):
    c = TestClient(create_app(services(), library_path=tmp_path / "tracking.sqlite3"))
    job = c.post("/library/jobs", json={"text": "JD：后端开发", "title": "后端开发"}).json()
    attempt = c.post(
        f"/library/applications/{job['id']}/attempts", json={"channel": "Boss直聘"}
    ).json()
    assert attempt["ordinal"] == 1
    event = c.post(
        f"/library/attempts/{attempt['id']}/events",
        json={"kind": "submitted", "occurred_at": "2026-01-05T09:00:00Z", "expected_revision": 1},
    )
    assert event.status_code == 201
    reminder = c.post(
        f"/library/attempts/{attempt['id']}/reminders",
        json={"due_at": "2026-01-20T09:00:00Z", "timezone": "Asia/Shanghai"},
    )
    assert reminder.status_code == 201
    ics = c.get(f"/library/reminders/{reminder.json()['id']}/calendar.ics")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text


def test_attempt_rejects_draft_kit(tmp_path):
    from tests.test_application_kits import build_run

    run, job = build_run(tmp_path)
    c = TestClient(create_app(services(), library_path=tmp_path / "kits.sqlite3"))
    kit = c.post(f"/library/runs/{run.id}/kits/0", json={"channels": ["greeting"]}).json()
    response = c.post(f"/library/applications/{job.id}/attempts", json={"kit_id": kit["id"]})
    assert response.status_code == 422


def test_legacy_board_stage_creates_unknown_date_timeline_record(tmp_path):
    c = TestClient(create_app(services(), library_path=tmp_path / "tracking.sqlite3"))
    job = c.post("/library/jobs", json={"text": "JD：后端开发", "title": "后端开发"}).json()
    saved = c.put(
        f"/library/applications/{job['id']}", json={"stage": "applied", "note": "保留备注"}
    )
    assert saved.status_code == 200, saved.text
    timeline = c.get(f"/library/applications/{job['id']}/timeline").json()
    assert timeline["current_stage"] == "applied"
    assert len(timeline["attempts"]) == 1
    assert timeline["attempts"][0]["applied_at"] is None
    assert any(event["kind"] == "legacy_snapshot" for event in timeline["events"])
    stats = c.get("/library/application-stats?from=2020-01-01&to=2030-01-01").json()
    assert stats["included"] == 0
    assert stats["unknown_date"] == 1


def test_out_of_order_reply_does_not_regress_stage_or_clear_job_note(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    store.update_application(job.id, ApplicationUpdate(stage="ready", note="保留岗位备注"))
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    tracking.add_event(
        attempt.id,
        EventCreate(kind="submitted", occurred_at="2026-12-24T09:00:00+08:00", expected_revision=1),
    )
    tracking.add_event(
        attempt.id,
        EventCreate(kind="interview", occurred_at="2026-12-26T09:00:00+08:00", expected_revision=2),
    )
    tracking.add_event(
        attempt.id,
        EventCreate(
            kind="replied", occurred_at="2026-12-25T09:00:00+08:00", expected_revision=3, note=""
        ),
    )
    assert store.applications()[0].stage == "interview"
    assert store.applications()[0].note == "保留岗位备注"


def test_same_idempotency_key_with_different_time_returns_409(tmp_path):
    c = TestClient(create_app(services(), library_path=tmp_path / "tracking.sqlite3"))
    job = c.post("/library/jobs", json={"text": "JD"}).json()
    attempt = c.post(f"/library/applications/{job['id']}/attempts", json={}).json()
    payload = {
        "kind": "submitted",
        "occurred_at": "2026-12-24T09:00:00Z",
        "expected_revision": 1,
        "idempotency_key": "same",
        "note": "same",
    }
    assert c.post(f"/library/attempts/{attempt['id']}/events", json=payload).status_code == 201
    changed = {**payload, "occurred_at": "2026-12-25T09:00:00Z", "expected_revision": 2}
    assert c.post(f"/library/attempts/{attempt['id']}/events", json=changed).status_code == 409


def test_attempt_operation_id_replays_same_attempt(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    payload = AttemptCreate(operation_id="attempt-double-click")
    first = tracking.create_attempt(job.id, payload)
    second = tracking.create_attempt(job.id, payload)
    assert first.id == second.id
    assert len(tracking.timeline(job.id).attempts) == 1
    changed = AttemptCreate(channel="different", operation_id="attempt-double-click")
    try:
        tracking.create_attempt(job.id, changed)
    except TrackingError:
        pass
    else:
        raise AssertionError("同键不同轮次载荷应拒绝")


def test_corrected_submission_is_removed_from_statistics(tmp_path):
    from datetime import datetime

    from app.business.application_stats import compute_stats

    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    submitted = tracking.add_event(
        attempt.id,
        EventCreate(
            kind="submitted",
            occurred_at="2026-12-24T09:00:00Z",
            expected_revision=1,
        ),
    )
    tracking.add_event(
        attempt.id,
        EventCreate(
            kind="corrected",
            occurred_at="2026-12-25T09:00:00Z",
            expected_revision=2,
            supersedes_id=submitted.id,
            note="误录投递",
        ),
    )
    stats = compute_stats(
        tracking.all_attempts(),
        tracking.all_events(),
        [job],
        from_=datetime.fromisoformat("2026-01-01T00:00:00+00:00"),
        to=datetime.fromisoformat("2027-01-01T00:00:00+00:00"),
    )
    assert stats.included == 0
    assert tracking.timeline(job.id).attempts[0].applied_at is None


def test_postponed_reminder_requires_new_time_and_reappears_open(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    reminder = tracking.add_reminder(attempt.id, ReminderCreate(due_at="2026-12-28T09:00:00+08:00"))
    try:
        tracking.patch_reminder(reminder.id, ReminderPatch(expected_revision=1, status="postponed"))
    except TrackingError:
        pass
    else:
        raise AssertionError("延后必须提供新时间")
    changed = tracking.patch_reminder(
        reminder.id,
        ReminderPatch(
            expected_revision=1,
            status="postponed",
            due_at="2026-12-30T09:00:00+08:00",
        ),
    )
    assert changed.status == "open"
    assert changed.due_at == "2026-12-30T09:00:00+08:00"
    visible = tracking.list_reminders("2026-12-29T00:00:00+08:00", "2026-12-31T00:00:00+08:00")
    assert [item.id for item in visible] == [reminder.id]


def test_stats_use_observation_cutoff_not_future_range_end(tmp_path):
    from datetime import datetime

    from app.business.application_stats import compute_stats

    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    tracking.add_event(
        attempt.id,
        EventCreate(kind="submitted", occurred_at="2026-01-20T09:00:00Z", expected_revision=1),
    )
    tracking.add_event(
        attempt.id,
        EventCreate(kind="interview", occurred_at="2026-01-25T09:00:00Z", expected_revision=2),
    )
    kwargs = {
        "from_": datetime.fromisoformat("2026-01-01T00:00:00+00:00"),
        "to": datetime.fromisoformat("2026-02-01T00:00:00+00:00"),
    }
    early = compute_stats(
        tracking.all_attempts(),
        tracking.all_events(),
        [job],
        cutoff=datetime.fromisoformat("2026-01-20T23:59:00+00:00"),
        **kwargs,
    )
    later = compute_stats(
        tracking.all_attempts(),
        tracking.all_events(),
        [job],
        cutoff=datetime.fromisoformat("2026-01-30T23:59:00+00:00"),
        **kwargs,
    )
    assert early.included == 1 and early.interview_numerator == 0
    assert later.included == 1 and later.interview_numerator == 1


def test_job_deletion_impact_previews_cascade_and_preserved_records(tmp_path):
    store = _store(tmp_path)
    job = _job(store)
    tracking = TrackingStore(store)
    attempt = tracking.create_attempt(job.id, AttemptCreate())
    tracking.add_reminder(attempt.id, ReminderCreate(due_at="2026-12-30T09:00:00Z"))
    impact = tracking.deletion_impact(job.id)
    assert impact.attempts == 1
    assert impact.reminders == 1
    assert impact.recommended_action == "archive"
