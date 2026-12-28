"""SQLite storage for a single local user's job and analysis history."""

import json
import logging
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID, uuid4

from app.core.logging import log_event
from app.schemas.library import (
    JobCardLabel,
    JobDraft,
    JobMark,
    LibraryJob,
    RunSummary,
    SavedResume,
    SavedRun,
)
from app.schemas.report import FinalReport
from app.schemas.workbench import ApplicationRecord, ApplicationUpdate, ConditionResult
from app.utils.resume_files import ResumeDocument

logger = logging.getLogger("jobpilot")
AUTO_CARD_DESCRIPTION_LENGTH = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, text TEXT NOT NULL, source TEXT,
    interest TEXT NOT NULL DEFAULT 'pending', note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_labels (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    title TEXT, company TEXT, city TEXT
);
CREATE TABLE IF NOT EXISTS job_card_labels (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    label TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_revisions (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    archived_at TEXT NOT NULL, snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, document TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resume_files (
    resume_id TEXT PRIMARY KEY REFERENCES resumes(id) ON DELETE CASCADE,
    content BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS current_resume (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    resume_id TEXT REFERENCES resumes(id) ON DELETE SET NULL
);
INSERT OR IGNORE INTO current_resume (singleton, resume_id)
    SELECT 1, (SELECT id FROM resumes ORDER BY created_at DESC, id DESC LIMIT 1)
    WHERE NOT EXISTS (SELECT 1 FROM current_resume);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, resume_id TEXT NOT NULL, resume_name TEXT NOT NULL, jobs TEXT NOT NULL,
    report TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_conditions (
    run_id TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE, checks TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS applications (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    stage TEXT NOT NULL, deadline TEXT, note TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS personal_materials (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_details (
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    job_index INTEGER NOT NULL, report TEXT NOT NULL, PRIMARY KEY (run_id, job_index)
);
CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source);
CREATE INDEX IF NOT EXISTS idx_job_revisions_job_id ON job_revisions(job_id);
CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC);
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL
);
"""

# Incremental migrations are idempotent DDL registered here and applied in order
# inside a transaction after the base SCHEMA.  Each version is recorded in
# ``schema_migrations`` so a repeat startup never rewrites user data.
INCREMENTAL_MIGRATIONS: list[tuple[int, list[str]]] = [
    (
        1,
        [
            "CREATE TABLE IF NOT EXISTS user_profile ("
            " id INTEGER PRIMARY KEY CHECK (id = 1),"
            " revision INTEGER NOT NULL DEFAULT 0,"
            " preferences_json TEXT NOT NULL,"
            " contact_json TEXT NOT NULL,"
            " target_roles_json TEXT NOT NULL,"
            " updated_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS facts ("
            " id TEXT PRIMARY KEY, kind TEXT NOT NULL, group_id TEXT NOT NULL,"
            " active_revision INTEGER NOT NULL, archived_at TEXT)",
            "CREATE TABLE IF NOT EXISTS fact_revisions ("
            " fact_id TEXT NOT NULL REFERENCES facts(id) ON DELETE CASCADE,"
            " revision INTEGER NOT NULL, content TEXT NOT NULL, source_type TEXT NOT NULL,"
            " resume_id TEXT, material_id TEXT, evidence_json TEXT,"
            " state TEXT NOT NULL, confirmed_at TEXT,"
            " PRIMARY KEY (fact_id, revision))",
            "CREATE INDEX IF NOT EXISTS idx_fact_revisions_fact_id ON fact_revisions(fact_id)",
            "CREATE TABLE IF NOT EXISTS answer_entries ("
            " id TEXT PRIMARY KEY, question_key TEXT NOT NULL, question TEXT NOT NULL,"
            " answer TEXT NOT NULL, scope TEXT NOT NULL, scope_ref TEXT,"
            " sensitivity TEXT NOT NULL, state TEXT NOT NULL, revision INTEGER NOT NULL,"
            " valid_until TEXT, updated_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_answer_entries_key ON answer_entries(question_key)",
        ],
    ),
    (
        2,
        [
            "CREATE TABLE IF NOT EXISTS resume_variants ("
            " id TEXT PRIMARY KEY, parent_id TEXT, run_id TEXT NOT NULL,"
            " job_index INTEGER NOT NULL, job_id TEXT NOT NULL, resume_id TEXT NOT NULL,"
            " jd_digest TEXT NOT NULL, source_digest TEXT NOT NULL,"
            " state TEXT NOT NULL, revision INTEGER NOT NULL,"
            " created_at TEXT NOT NULL, finalized_at TEXT)",
            "CREATE TABLE IF NOT EXISTS variant_revisions ("
            " variant_id TEXT NOT NULL REFERENCES resume_variants(id) ON DELETE CASCADE,"
            " revision INTEGER NOT NULL, document_json TEXT NOT NULL,"
            " changes_json TEXT NOT NULL, fact_refs_json TEXT NOT NULL,"
            " template_id TEXT NOT NULL, digest TEXT NOT NULL, created_at TEXT NOT NULL,"
            " PRIMARY KEY (variant_id, revision))",
            "CREATE INDEX IF NOT EXISTS idx_resume_variants_job_id ON resume_variants(job_id)",
        ],
    ),
    (
        3,
        [
            "CREATE TABLE IF NOT EXISTS application_kits ("
            " id TEXT PRIMARY KEY, run_id TEXT NOT NULL, job_index INTEGER NOT NULL,"
            " job_id TEXT NOT NULL, variant_id TEXT, variant_revision INTEGER,"
            " revision INTEGER NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS kit_items ("
            " id TEXT PRIMARY KEY, kit_id TEXT NOT NULL REFERENCES application_kits(id)"
            " ON DELETE CASCADE, kind TEXT NOT NULL, body TEXT NOT NULL,"
            " fact_refs_json TEXT NOT NULL, status TEXT NOT NULL,"
            " needs_confirmation_json TEXT NOT NULL, revision INTEGER NOT NULL,"
            " sort INTEGER NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_application_kits_run"
            " ON application_kits(run_id, job_index)",
            "CREATE INDEX IF NOT EXISTS idx_kit_items_kit ON kit_items(kit_id)",
        ],
    ),
    (
        4,
        [
            "CREATE TABLE IF NOT EXISTS application_attempts ("
            " id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,"
            " ordinal INTEGER NOT NULL, variant_id TEXT, variant_revision INTEGER,"
            " kit_id TEXT, applied_at TEXT, channel TEXT, outcome TEXT, closed_at TEXT,"
            " revision INTEGER NOT NULL,"
            " UNIQUE (job_id, ordinal))",
            "CREATE TABLE IF NOT EXISTS application_events ("
            " id TEXT PRIMARY KEY,"
            " attempt_id TEXT NOT NULL REFERENCES application_attempts(id) ON DELETE CASCADE,"
            " kind TEXT NOT NULL, occurred_at TEXT NOT NULL, recorded_at TEXT NOT NULL,"
            " source TEXT NOT NULL, effective_stage TEXT NOT NULL,"
            " note TEXT NOT NULL DEFAULT '', idempotency_key TEXT, supersedes_id TEXT)",
            "CREATE TABLE IF NOT EXISTS reminders ("
            " id TEXT PRIMARY KEY,"
            " attempt_id TEXT NOT NULL REFERENCES application_attempts(id) ON DELETE CASCADE,"
            " due_at TEXT NOT NULL, timezone TEXT NOT NULL,"
            " status TEXT NOT NULL, revision INTEGER NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_application_attempts_job"
            " ON application_attempts(job_id, ordinal)",
            "CREATE INDEX IF NOT EXISTS idx_application_events_attempt"
            " ON application_events(attempt_id, occurred_at)",
            "CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(due_at, status)",
        ],
    ),
    (
        5,
        [
            "CREATE TABLE IF NOT EXISTS company_notes ("
            " id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,"
            " title TEXT NOT NULL, source_url TEXT, excerpt TEXT NOT NULL,"
            " observed_on TEXT NOT NULL, category TEXT NOT NULL,"
            " revision INTEGER NOT NULL, created_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS interview_sessions ("
            " id TEXT PRIMARY KEY, attempt_id TEXT, run_id TEXT NOT NULL,"
            " job_index INTEGER NOT NULL, job_id TEXT NOT NULL, variant_id TEXT,"
            " plan_json TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL,"
            " debrief_json TEXT, created_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS interview_turns ("
            " id TEXT PRIMARY KEY,"
            " session_id TEXT NOT NULL REFERENCES interview_sessions(id) ON DELETE CASCADE,"
            " question_id TEXT NOT NULL, answer TEXT NOT NULL,"
            " feedback_json TEXT NOT NULL, created_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_company_notes_job ON company_notes(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_interview_sessions_job ON interview_sessions(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_interview_turns_session ON interview_turns(session_id)",
        ],
    ),
    (
        6,
        [
            "ALTER TABLE application_kits ADD COLUMN requested_mode TEXT NOT NULL DEFAULT 'local'",
            "ALTER TABLE application_kits ADD COLUMN effective_mode TEXT NOT NULL DEFAULT 'local'",
            "ALTER TABLE application_kits ADD COLUMN degraded_reason TEXT",
            "ALTER TABLE kit_items ADD COLUMN answer_refs_json TEXT NOT NULL DEFAULT '[]'",
            "ALTER TABLE interview_turns ADD COLUMN requested_mode TEXT NOT NULL DEFAULT 'local'",
            "ALTER TABLE interview_turns ADD COLUMN effective_mode TEXT NOT NULL DEFAULT 'local'",
            "ALTER TABLE interview_turns ADD COLUMN degraded_reason TEXT",
        ],
    ),
    (
        7,
        [
            "ALTER TABLE application_kits ADD COLUMN selected_items_json "
            "TEXT NOT NULL DEFAULT '[]'",
            "ALTER TABLE kit_items ADD COLUMN question TEXT",
            "CREATE TABLE IF NOT EXISTS generation_operations ("
            " operation_type TEXT NOT NULL, operation_id TEXT NOT NULL,"
            " request_digest TEXT NOT NULL, resource_id TEXT, state TEXT NOT NULL,"
            " created_at TEXT NOT NULL,"
            " PRIMARY KEY (operation_type, operation_id))",
        ],
    ),
    (
        8,
        [
            "ALTER TABLE application_attempts ADD COLUMN source_type "
            "TEXT NOT NULL DEFAULT 'unknown'",
        ],
    ),
    (
        9,
        [
            "ALTER TABLE reminders ADD COLUMN needs_reschedule INTEGER NOT NULL DEFAULT 0",
            "UPDATE reminders SET needs_reschedule = 1 WHERE status = 'postponed'",
        ],
    ),
    (
        10,
        [
            "ALTER TABLE interview_sessions ADD COLUMN variant_revision INTEGER",
            "CREATE INDEX IF NOT EXISTS idx_interview_sessions_attempt "
            "ON interview_sessions(attempt_id)",
            "CREATE INDEX IF NOT EXISTS idx_interview_sessions_run "
            "ON interview_sessions(run_id, job_index)",
        ],
    ),
]


class LibraryStore:
    def __init__(self, path: Path):
        self.path = path
        self._schema_version: int | None = None
        self._init_lock = Lock()

    def _ensure_initialized(self, db: sqlite3.Connection) -> None:
        current = db.execute("PRAGMA schema_version").fetchone()[0]
        if self._schema_version is not None and current == self._schema_version:
            return
        with self._init_lock:
            current = db.execute("PRAGMA schema_version").fetchone()[0]
            if self._schema_version is not None and current == self._schema_version:
                return
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
            _migrate_card_descriptions(db)
            _apply_incremental_migrations(db)
            self._schema_version = db.execute("PRAGMA schema_version").fetchone()[0]
            log_event(logger, "library.store.initialized", node="library", status="success")

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA secure_delete = ON")
            self._ensure_initialized(db)
            with db:
                yield db

    def materials(self):
        with self.connection() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,name,content FROM personal_materials ORDER BY rowid DESC"
                )
            ]

    def add_material(self, draft):
        row = {"id": str(uuid4()), **draft.model_dump()}
        with self.connection() as db:
            db.execute("INSERT INTO personal_materials VALUES (:id, :name, :content)", row)
        log_event(logger, "materials.saved", node="library", status="success")
        return row

    def delete_material(self, identity):
        with self.connection() as db:
            deleted = db.execute(
                "DELETE FROM personal_materials WHERE id=?", (str(identity),)
            ).rowcount
        log_event(logger, "materials.deleted", node="library", item_count=deleted)
        return deleted

    def jobs(self):
        with self.connection() as db:
            return [
                self._read_job(row)
                for row in db.execute(SELECT_JOBS + " ORDER BY updated_at DESC, id")
            ]

    def add_job(self, draft: JobDraft, replace_existing: bool = False):
        identity = str(uuid4())
        now = timestamp()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            source = canonical_source(draft.source)
            if source:
                row = db.execute(SELECT_JOBS + " WHERE source = ?", (source,)).fetchone()
            else:
                row = db.execute(
                    SELECT_JOBS + " WHERE source IS NULL AND text = ?",
                    (draft.text,),
                ).fetchone()
            if row:
                existing = self._read_job(row)
                if existing.text == draft.text:
                    return existing
                if not replace_existing:
                    raise ExistingJob(str(existing.id))
                db.execute(
                    "INSERT INTO job_revisions VALUES (?, ?, ?)",
                    (str(existing.id), now, existing.model_dump_json()),
                )
                identity = str(existing.id)
                db.execute(
                    "UPDATE jobs SET text=?, updated_at=? WHERE id=?", (draft.text, now, identity)
                )
                self._write_labels(db, identity, draft)
                return self._job(db, identity)
            db.execute(
                "INSERT INTO jobs (id, text, source, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (identity, draft.text, source, now, now),
            )
            self._write_labels(db, identity, draft)
            return self._job(db, identity)

    @staticmethod
    def _write_labels(db, identity, draft):
        db.execute(
            "INSERT OR REPLACE INTO job_labels VALUES (?, ?, ?, ?)",
            (identity, draft.title, draft.company, draft.city),
        )

    def revisions(self, identity: UUID):
        with self.connection() as db:
            rows = db.execute(
                "SELECT snapshot FROM job_revisions WHERE job_id=? ORDER BY archived_at DESC",
                (str(identity),),
            ).fetchall()
        return [LibraryJob.model_validate_json(row["snapshot"]) for row in rows]

    def update_job(self, identity: UUID, mark: JobMark):
        with self.connection() as db:
            db.execute(
                "UPDATE jobs SET interest=?, note=?, updated_at=? WHERE id=?",
                (mark.interest, mark.note, timestamp(), str(identity)),
            )
            return self._job(db, str(identity))

    def set_card_label(self, identity: UUID, card: JobCardLabel) -> LibraryJob | None:
        job_id = str(identity)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._job(db, job_id) is None:
                return None
            if card.label:
                db.execute(
                    "INSERT INTO job_card_labels (job_id, label) VALUES (?, ?) "
                    "ON CONFLICT(job_id) DO UPDATE SET label=excluded.label",
                    (job_id, card.label),
                )
            else:
                db.execute("DELETE FROM job_card_labels WHERE job_id=?", (job_id,))
            return self._job(db, job_id)

    def delete_job(self, identity: UUID) -> bool:
        with self.connection() as db:
            return bool(db.execute("DELETE FROM jobs WHERE id=?", (str(identity),)).rowcount)

    def selected_jobs(self, identities: list[UUID]):
        with self.connection() as db:
            return [self._job(db, str(identity)) for identity in identities]

    @staticmethod
    def _job(db, identity):
        row = db.execute(SELECT_JOBS + " WHERE id=?", (identity,)).fetchone()
        return LibraryStore._read_job(row) if row else None

    @staticmethod
    def _read_job(row) -> LibraryJob:
        job = dict(row)
        if not job["card_label"]:
            caption = " · ".join(
                " ".join(value.split()) for value in (job["title"], job["company"]) if value
            )
            if not caption:
                generic = {"职位描述", "岗位描述", "岗位职责", "任职要求", "job description"}
                lines = (" ".join(line.split()) for line in job["text"].splitlines())
                caption = next(
                    (
                        line
                        for line in lines
                        if line and line.strip(" #：:").casefold() not in generic
                    ),
                    " ".join(job["text"].split()),
                )
            job["card_label"] = caption[:AUTO_CARD_DESCRIPTION_LENGTH]
        return LibraryJob.model_validate(job)

    def resumes(self):
        with self.connection() as db:
            return [
                SavedResume.model_validate(dict(row))
                for row in db.execute(SELECT_RESUMES + " ORDER BY created_at DESC")
            ]

    def active_resume(self) -> SavedResume | None:
        with self.connection() as db:
            row = db.execute(
                SELECT_RESUMES + " JOIN current_resume ON resumes.id=current_resume.resume_id"
            ).fetchone()
        return SavedResume.model_validate(dict(row)) if row else None

    def activate_resume(self, identity: UUID) -> SavedResume | None:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(SELECT_RESUMES + " WHERE id=?", (str(identity),)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE current_resume SET resume_id=? WHERE singleton=1", (str(identity),))
        return SavedResume.model_validate(dict(row))

    def add_resume(
        self,
        name: str,
        document: ResumeDocument,
        activate: bool = False,
        original: bytes | None = None,
    ) -> SavedResume:
        identity = uuid4()
        now = timestamp()
        data = json.dumps(
            {"text": document.text, "lines": document.lines, "source_id": document.source_id},
            ensure_ascii=False,
        )
        with self.connection() as db:
            db.execute("INSERT INTO resumes VALUES (?, ?, ?, ?)", (str(identity), name, data, now))
            if original is not None:
                db.execute("INSERT INTO resume_files VALUES (?, ?)", (str(identity), original))
            if activate:
                db.execute(
                    "UPDATE current_resume SET resume_id=? WHERE singleton=1", (str(identity),)
                )
        return SavedResume(
            id=identity, name=name, created_at=now, has_original_file=original is not None
        )

    def resume_preview(self, identity: UUID) -> tuple[bytes, str] | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT resumes.name, resume_files.content, CASE WHEN resume_files.content "
                "IS NULL THEN json_extract(resumes.document, '$.text') END AS extracted "
                "FROM resumes LEFT JOIN resume_files ON resumes.id=resume_files.resume_id "
                "WHERE resumes.id=?",
                (str(identity),),
            ).fetchone()
        if row is None:
            return None
        if row["content"] is None:
            return row["extracted"].encode("utf-8"), "text/plain"
        media_type = (
            "application/pdf" if Path(row["name"]).suffix.lower() == ".pdf" else "text/plain"
        )
        return row["content"], media_type

    def resume(self, identity: UUID):
        with self.connection() as db:
            row = db.execute(
                "SELECT name, document FROM resumes WHERE id=?", (str(identity),)
            ).fetchone()
        if not row:
            return None
        document = json.loads(row["document"])
        document["lines"] = tuple(tuple(line) for line in document["lines"])
        return row["name"], ResumeDocument(**document)

    def delete_resume(self, identity: UUID) -> bool:
        with self.connection() as db:
            return bool(db.execute("DELETE FROM resumes WHERE id=?", (str(identity),)).rowcount)

    def add_run(
        self,
        resume_id: UUID,
        name: str,
        jobs: list[LibraryJob],
        report: FinalReport,
        conditions: dict[int, list[ConditionResult]],
        operation_id: str | None = None,
    ):
        run = SavedRun(
            id=uuid4(),
            resume_id=resume_id,
            resume_name=name,
            created_at=timestamp(),
            job_count=len(jobs),
            status=report.status,
            jobs=jobs,
            report=report,
            conditions=conditions,
        )
        snapshots = json.dumps([job.model_dump(mode="json") for job in jobs], ensure_ascii=False)
        with self.connection() as db:
            db.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(run.id),
                    str(resume_id),
                    name,
                    snapshots,
                    report.model_dump_json(),
                    run.created_at,
                ),
            )
            checks = {
                index: [check.model_dump() for check in group]
                for index, group in conditions.items()
            }
            db.execute(
                "INSERT INTO run_conditions VALUES (?, ?)",
                (str(run.id), json.dumps(checks, ensure_ascii=False)),
            )
            if operation_id:
                db.execute(
                    "UPDATE generation_operations SET resource_id = ?, state = 'completed' "
                    "WHERE operation_type = 'run' AND operation_id = ?",
                    (str(run.id), operation_id),
                )
        return run

    def save_detail(
        self, identity: UUID, index: int, report: FinalReport, *, base: FinalReport | None = None
    ):
        if base is None:
            data = report.model_dump_json()
        else:
            delta = {
                key: value
                for key, value in report.model_dump(mode="json").items()
                if getattr(report, key) != getattr(base, key)
            }
            data = json.dumps({"delta_v1": delta}, ensure_ascii=False)
        with self.connection() as db:
            db.execute(
                "INSERT OR REPLACE INTO run_details VALUES (?, ?, ?)",
                (str(identity), index, data),
            )

    def runs(self):
        query = """
        SELECT id, resume_id, resume_name, created_at, json_array_length(jobs) AS job_count,
        json_extract(report, '$.status') AS status FROM runs ORDER BY created_at DESC
        """
        with self.connection() as db:
            return [RunSummary.model_validate(dict(row)) for row in db.execute(query)]

    def run(self, identity: UUID):
        with self.connection() as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (str(identity),)).fetchone()
            checks = db.execute(
                "SELECT checks FROM run_conditions WHERE run_id=?", (str(identity),)
            ).fetchone()
            detail_rows = db.execute(
                "SELECT job_index, report FROM run_details WHERE run_id=?", (str(identity),)
            ).fetchall()
        if not row:
            return None
        jobs = json.loads(row["jobs"])
        report = FinalReport.model_validate_json(row["report"])

        def restore(data):
            stored = json.loads(data)
            if "delta_v1" in stored:
                stored = {**report.model_dump(mode="json"), **stored["delta_v1"]}
            return FinalReport.model_validate_json(json.dumps(stored))

        return SavedRun(
            id=row["id"],
            resume_id=row["resume_id"],
            resume_name=row["resume_name"],
            created_at=row["created_at"],
            job_count=len(jobs),
            status=report.status,
            jobs=jobs,
            report=report,
            conditions=json.loads(checks["checks"]) if checks else {},
            detail_reports={d["job_index"]: restore(d["report"]) for d in detail_rows},
        )

    def applications(self):
        with self.connection() as db:
            return [
                ApplicationRecord.model_validate(dict(row))
                for row in db.execute("SELECT * FROM applications ORDER BY updated_at DESC")
            ]

    def update_application(self, identity: UUID, update: ApplicationUpdate):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._job(db, str(identity)) is None:
                return None
            record = ApplicationRecord(
                job_id=identity, updated_at=timestamp(), **update.model_dump()
            )
            db.execute(
                "INSERT OR REPLACE INTO applications VALUES (?, ?, ?, ?, ?)",
                (
                    str(identity),
                    record.stage,
                    record.deadline.isoformat() if record.deadline else None,
                    record.note,
                    record.updated_at,
                ),
            )
            return record

    def delete_run(self, identity: UUID) -> bool:
        with self.connection() as db:
            return bool(db.execute("DELETE FROM runs WHERE id=?", (str(identity),)).rowcount)


def _has_legacy_description_limit(db: sqlite3.Connection) -> bool:
    row = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='job_card_labels'"
    ).fetchone()
    return "BETWEEN 1 AND 20" in row["sql"]


def _apply_incremental_migrations(db: sqlite3.Connection) -> None:
    applied = {
        row["version"] for row in db.execute("SELECT version FROM schema_migrations").fetchall()
    }
    for version, statements in INCREMENTAL_MIGRATIONS:
        if version in applied:
            continue
        with db:
            for statement in statements:
                db.execute(statement)
            if version == 6:
                _scrub_debrief_commands(db)
            db.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, timestamp()),
            )
        log_event(
            logger,
            "library.migration.applied",
            node="library",
            status="success",
            item_count=version,
        )


def _scrub_debrief_commands(db: sqlite3.Connection) -> None:
    allowed = {"actual_questions", "reflection", "todos", "saved_fact_id", "saved_answer_id"}
    rows = db.execute(
        "SELECT id, debrief_json FROM interview_sessions WHERE debrief_json IS NOT NULL"
    ).fetchall()
    invalid = 0
    changed = 0
    for row in rows:
        try:
            value = json.loads(row["debrief_json"])
            if not isinstance(value, dict):
                raise ValueError("debrief must be an object")
        except (ValueError, TypeError, json.JSONDecodeError):
            invalid += 1
            continue
        cleaned = {key: value[key] for key in allowed if key in value}
        if cleaned != value:
            changed += 1
            db.execute(
                "UPDATE interview_sessions SET debrief_json = ? WHERE id = ?",
                (json.dumps(cleaned, ensure_ascii=False), row["id"]),
            )
    if invalid:
        raise ValueError(f"无法安全清理 {invalid} 条复盘记录")
    if changed:
        log_event(
            logger,
            "library.debrief.sanitized",
            node="library",
            status="success",
            item_count=changed,
        )


def _migrate_card_descriptions(db: sqlite3.Connection):
    if not _has_legacy_description_limit(db):
        return
    db.execute("BEGIN IMMEDIATE")
    with db:
        if not _has_legacy_description_limit(db):
            return
        db.execute(
            "CREATE TABLE job_card_labels_new ("
            "job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE, label TEXT NOT NULL)"
        )
        db.execute(
            "INSERT INTO job_card_labels_new (job_id, label) "
            "SELECT job_id, label FROM job_card_labels"
        )
        db.execute("DROP TABLE job_card_labels")
        db.execute("ALTER TABLE job_card_labels_new RENAME TO job_card_labels")
    log_event(logger, "library.card_description.migrated", node="library", status="success")


SELECT_RESUMES = (
    "SELECT id, name, created_at, EXISTS(SELECT 1 FROM resume_files "
    "WHERE resume_files.resume_id=resumes.id) AS has_original_file FROM resumes"
)


SELECT_JOBS = (
    "SELECT jobs.*, job_labels.title, job_labels.company, job_labels.city, "
    "job_card_labels.label AS card_label FROM jobs "
    "LEFT JOIN job_labels ON job_labels.job_id=jobs.id "
    "LEFT JOIN job_card_labels ON job_card_labels.job_id=jobs.id"
)


class ExistingJob(ValueError):
    pass


class InvalidSourceUrl(ValueError):
    pass


def canonical_source(source: str | None) -> str | None:
    if not source:
        return None
    parts = urlsplit(source)
    if (
        parts.scheme.lower() not in {"http", "https"}
        or not parts.hostname
        or parts.username
        or parts.password
    ):
        raise InvalidSourceUrl("请输入公开的 HTTP 或 HTTPS 岗位来源链接")
    scheme = parts.scheme.lower()
    host = parts.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    port = parts.port
    if port and (scheme, port) not in {("http", 80), ("https", 443)}:
        host += f":{port}"
    # Strip only established tracking fields. Other query parameters can identify a job.
    pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    return urlunsplit((scheme, host, parts.path or "/", urlencode(pairs), ""))


def timestamp() -> str:
    return datetime.now(UTC).isoformat()
