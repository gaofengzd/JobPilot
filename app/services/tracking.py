"""Application tracking storage: attempts, events, reminders (R12)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.core.logging import log_event
from app.schemas.tracking import (
    ApplicationEvent,
    Attempt,
    AttemptCreate,
    EventCreate,
    Reminder,
    ReminderCreate,
    ReminderPatch,
    Timeline,
)
from app.services.library import LibraryStore, timestamp

logger = __import__("logging").getLogger("jobpilot")

STAGE_FOR_KIND = {
    "prepared": "ready",
    "submitted": "applied",
    "replied": "applied",
    "written_test": "applied",
    "interview": "interview",
    "offer": "closed",
    "rejected": "closed",
    "withdrawn": "closed",
    "closed": "closed",
    "corrected": None,
    "legacy_snapshot": None,
}
CLOSING_KINDS = {"offer", "rejected", "withdrawn", "closed"}


class TrackingError(ValueError):
    """A user-correctable tracking problem (mapped to 422/404 by the route)."""


class TrackingConflict(ValueError):
    def __init__(self, current: int):
        self.current = current
        super().__init__(str(current))


class TrackingStore:
    def __init__(self, library: LibraryStore):
        self.library = library

    # ------------------------------------------------------------- attempts

    def create_attempt(self, job_id: UUID, payload: AttemptCreate) -> Attempt:
        identity = str(uuid4())
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM jobs WHERE id = ?", (str(job_id),)).fetchone() is None:
                raise TrackingError("岗位不存在")
            self._validate_variant(db, job_id, payload)
            self._validate_kit(db, job_id, payload)
            ordinal = db.execute(
                "SELECT COALESCE(MAX(ordinal), 0) + 1 FROM application_attempts WHERE job_id = ?",
                (str(job_id),),
            ).fetchone()[0]
            db.execute(
                "INSERT INTO application_attempts (id, job_id, ordinal, variant_id, "
                "variant_revision, kit_id, applied_at, channel, outcome, closed_at, revision) "
                "VALUES (?, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL, 1)",
                (
                    identity,
                    str(job_id),
                    ordinal,
                    str(payload.variant_id) if payload.variant_id else None,
                    payload.variant_revision,
                    str(payload.kit_id) if payload.kit_id else None,
                    payload.channel,
                ),
            )
            if ordinal == 1:
                self._migrate_legacy(db, job_id, identity)
            row = db.execute(
                "SELECT * FROM application_attempts WHERE id = ?", (identity,)
            ).fetchone()
        return self._attempt_from_row(row)

    def _validate_variant(self, db, job_id: UUID, payload: AttemptCreate) -> None:
        if payload.variant_id is None:
            return
        row = db.execute(
            "SELECT job_id, state, revision FROM resume_variants WHERE id = ?",
            (str(payload.variant_id),),
        ).fetchone()
        if row is None:
            raise TrackingError("引用的简历版本不存在")
        if row["job_id"] != str(job_id):
            raise TrackingError("简历版本与岗位不一致")
        if row["state"] != "approved":
            raise TrackingError("只有已定稿的版本才能绑定投递")
        if row["revision"] != payload.variant_revision:
            raise TrackingError("简历版本已变化，请刷新后重试")

    def _validate_kit(self, db, job_id: UUID, payload: AttemptCreate) -> None:
        if payload.kit_id is None:
            return
        row = db.execute(
            "SELECT job_id FROM application_kits WHERE id = ?", (str(payload.kit_id),)
        ).fetchone()
        if row is None:
            raise TrackingError("引用的材料包不存在")
        if row["job_id"] != str(job_id):
            raise TrackingError("材料包与岗位不一致")

    def _migrate_legacy(self, db, job_id: UUID, attempt_id: str) -> None:
        already = db.execute(
            "SELECT 1 FROM application_events WHERE attempt_id = ? AND kind = 'legacy_snapshot'",
            (attempt_id,),
        ).fetchone()
        if already:
            return
        old = db.execute("SELECT * FROM applications WHERE job_id = ?", (str(job_id),)).fetchone()
        if old is None:
            return
        summary = json.dumps(
            {"stage": old["stage"], "deadline": old["deadline"], "note": old["note"]},
            ensure_ascii=False,
        )
        db.execute(
            "INSERT INTO application_events (id, attempt_id, kind, occurred_at, recorded_at, "
            "source, effective_stage, note, idempotency_key, supersedes_id) "
            "VALUES (?, ?, 'legacy_snapshot', ?, ?, 'manual', ?, ?, ?, NULL)",
            (
                str(uuid4()),
                attempt_id,
                old["updated_at"],
                timestamp(),
                old["stage"],
                summary,
                f"legacy:{job_id}",
            ),
        )

    # --------------------------------------------------------------- events

    def add_event(self, attempt_id: UUID, payload: EventCreate) -> ApplicationEvent:
        identity = str(uuid4())
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            attempt = db.execute(
                "SELECT * FROM application_attempts WHERE id = ?", (str(attempt_id),)
            ).fetchone()
            if attempt is None:
                raise TrackingError("投递轮次不存在")
            if payload.idempotency_key:
                existing = db.execute(
                    "SELECT * FROM application_events WHERE attempt_id = ? AND idempotency_key = ?",
                    (str(attempt_id), payload.idempotency_key),
                ).fetchone()
                if existing:
                    if existing["kind"] == payload.kind and existing["note"] == payload.note:
                        return self._event_from_row(existing)
                    raise TrackingError("相同幂等键但内容不同，请勿重复提交")
            if attempt["revision"] != payload.expected_revision:
                raise TrackingConflict(attempt["revision"])

            stage = STAGE_FOR_KIND.get(payload.kind)
            current_stage = db.execute(
                "SELECT stage FROM applications WHERE job_id = ?", (attempt["job_id"],)
            ).fetchone()
            effective_stage = (
                stage
                if stage is not None
                else (current_stage["stage"] if current_stage else "ready")
            )
            db.execute(
                "INSERT INTO application_events (id, attempt_id, kind, occurred_at, recorded_at, "
                "source, effective_stage, note, idempotency_key, supersedes_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    identity,
                    str(attempt_id),
                    payload.kind,
                    payload.occurred_at,
                    timestamp(),
                    payload.source,
                    effective_stage,
                    payload.note,
                    payload.idempotency_key,
                    str(payload.supersedes_id) if payload.supersedes_id else None,
                ),
            )
            self._project(db, attempt, payload, stage)
            db.execute(
                "UPDATE application_attempts SET revision = revision + 1 WHERE id = ?",
                (str(attempt_id),),
            )
            row = db.execute(
                "SELECT * FROM application_events WHERE id = ?", (identity,)
            ).fetchone()
        log_event(logger, "tracking.event_recorded", node="tracking", status="success")
        return self._event_from_row(row)

    def _project(self, db, attempt, payload: EventCreate, stage: str | None) -> None:
        """Project the event back onto the legacy single-row board."""
        if payload.kind == "submitted":
            db.execute(
                "UPDATE application_attempts SET applied_at = ? WHERE id = ?",
                (payload.occurred_at, attempt["id"]),
            )
        if payload.kind in CLOSING_KINDS:
            db.execute(
                "UPDATE application_attempts SET outcome = ?, closed_at = ? WHERE id = ?",
                (payload.kind, timestamp(), attempt["id"]),
            )
        if stage is not None:
            db.execute(
                "INSERT INTO applications (job_id, stage, deadline, note, updated_at) "
                "VALUES (?, ?, (SELECT deadline FROM applications WHERE job_id = ?), ?, ?) "
                "ON CONFLICT(job_id) DO UPDATE SET stage = excluded.stage, "
                "note = excluded.note, updated_at = excluded.updated_at",
                (attempt["job_id"], stage, attempt["job_id"], payload.note, timestamp()),
            )

    # ---------------------------------------------------------------- reads

    def timeline(self, job_id: UUID) -> Timeline:
        with self.library.connection() as db:
            attempts = db.execute(
                "SELECT * FROM application_attempts WHERE job_id = ? ORDER BY ordinal",
                (str(job_id),),
            ).fetchall()
            events = db.execute(
                "SELECT e.* FROM application_events e JOIN application_attempts a "
                "ON a.id = e.attempt_id WHERE a.job_id = ? "
                "ORDER BY e.occurred_at, e.recorded_at, e.id",
                (str(job_id),),
            ).fetchall()
            current = db.execute(
                "SELECT stage FROM applications WHERE job_id = ?", (str(job_id),)
            ).fetchone()
        return Timeline(
            job_id=job_id,
            attempts=[self._attempt_from_row(row) for row in attempts],
            events=[self._event_from_row(row) for row in events],
            current_stage=current["stage"] if current else "ready",
        )

    def all_attempts(self) -> list[Attempt]:
        with self.library.connection() as db:
            rows = db.execute("SELECT * FROM application_attempts ORDER BY ordinal").fetchall()
        return [self._attempt_from_row(row) for row in rows]

    def all_events(self) -> list[ApplicationEvent]:
        with self.library.connection() as db:
            rows = db.execute(
                "SELECT * FROM application_events ORDER BY occurred_at, recorded_at, id"
            ).fetchall()
        return [self._event_from_row(row) for row in rows]

    @staticmethod
    def _attempt_from_row(row) -> Attempt:
        return Attempt(
            id=UUID(row["id"]),
            job_id=UUID(row["job_id"]),
            ordinal=row["ordinal"],
            variant_id=UUID(row["variant_id"]) if row["variant_id"] else None,
            variant_revision=row["variant_revision"],
            kit_id=UUID(row["kit_id"]) if row["kit_id"] else None,
            applied_at=row["applied_at"],
            channel=row["channel"],
            outcome=row["outcome"],
            closed_at=row["closed_at"],
            revision=row["revision"],
        )

    @staticmethod
    def _event_from_row(row) -> ApplicationEvent:
        return ApplicationEvent(
            id=UUID(row["id"]),
            attempt_id=UUID(row["attempt_id"]),
            kind=row["kind"],
            occurred_at=row["occurred_at"],
            recorded_at=row["recorded_at"],
            source=row["source"],
            effective_stage=row["effective_stage"],
            note=row["note"],
            idempotency_key=row["idempotency_key"],
            supersedes_id=UUID(row["supersedes_id"]) if row["supersedes_id"] else None,
        )

    # ------------------------------------------------------------ reminders

    def list_reminders(self, from_: str, to: str) -> list[Reminder]:
        with self.library.connection() as db:
            rows = db.execute(
                "SELECT * FROM reminders WHERE due_at >= ? AND due_at <= ? AND status = 'open' "
                "ORDER BY due_at",
                (from_, to),
            ).fetchall()
        return [self._reminder_from_row(row) for row in rows]

    def add_reminder(self, attempt_id: UUID, payload: ReminderCreate) -> Reminder:
        identity = str(uuid4())
        with self.library.connection() as db:
            if (
                db.execute(
                    "SELECT 1 FROM application_attempts WHERE id = ?", (str(attempt_id),)
                ).fetchone()
                is None
            ):
                raise TrackingError("投递轮次不存在")
            db.execute(
                "INSERT INTO reminders (id, attempt_id, due_at, timezone, status, revision) "
                "VALUES (?, ?, ?, ?, 'open', 1)",
                (identity, str(attempt_id), payload.due_at, payload.timezone),
            )
            row = db.execute("SELECT * FROM reminders WHERE id = ?", (identity,)).fetchone()
        log_event(logger, "reminder.updated", node="tracking", status="success")
        return self._reminder_from_row(row)

    def patch_reminder(self, reminder_id: UUID, patch: ReminderPatch) -> Reminder | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM reminders WHERE id = ?", (str(reminder_id),)).fetchone()
            if row is None:
                return None
            if row["revision"] != patch.expected_revision:
                raise TrackingConflict(row["revision"])
            due_at = patch.due_at if patch.due_at is not None else row["due_at"]
            db.execute(
                "UPDATE reminders SET status = ?, due_at = ?, revision = revision + 1 WHERE id = ?",
                (patch.status, due_at, str(reminder_id)),
            )
            fresh = db.execute(
                "SELECT * FROM reminders WHERE id = ?", (str(reminder_id),)
            ).fetchone()
        log_event(logger, "reminder.updated", node="tracking", status="success")
        return self._reminder_from_row(fresh)

    def reminder(self, reminder_id: UUID) -> Reminder | None:
        with self.library.connection() as db:
            row = db.execute("SELECT * FROM reminders WHERE id = ?", (str(reminder_id),)).fetchone()
        return self._reminder_from_row(row) if row else None

    @staticmethod
    def _reminder_from_row(row) -> Reminder:
        return Reminder(
            id=UUID(row["id"]),
            attempt_id=UUID(row["attempt_id"]),
            due_at=row["due_at"],
            timezone=row["timezone"],
            status=row["status"],
            revision=row["revision"],
        )


def parse_dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed
