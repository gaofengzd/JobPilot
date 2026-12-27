"""Interview sessions, company notes and practice turns (R13)."""

from __future__ import annotations

from uuid import UUID, uuid4

from app.agents.interview_coach import feedback_for
from app.business.interview_plan import build_plan
from app.core.logging import log_event
from app.schemas.interview_session import (
    AnswerCreate,
    CompanyNote,
    CompanyNoteCreate,
    CompanyNotePatch,
    Debrief,
    InterviewPlan,
    InterviewSession,
    InterviewTurn,
    SessionCreate,
)
from app.services.dossier import DossierStore
from app.services.library import LibraryStore, timestamp
from app.services.resume_variants import ResumeVariantStore

logger = __import__("logging").getLogger("jobpilot")


class SessionError(ValueError):
    """A user-correctable interview session problem (mapped to 422/404)."""


class InterviewSessionStore:
    def __init__(self, library: LibraryStore, llm=None):
        self.library = library
        self.llm = llm

    # ----------------------------------------------------------- company notes

    def list_notes(self, job_id: UUID) -> list[CompanyNote]:
        with self.library.connection() as db:
            rows = db.execute(
                "SELECT * FROM company_notes WHERE job_id = ? ORDER BY observed_on DESC, id",
                (str(job_id),),
            ).fetchall()
        return [self._note_from_row(row) for row in rows]

    def add_note(self, job_id: UUID, payload: CompanyNoteCreate) -> CompanyNote:
        identity = str(uuid4())
        with self.library.connection() as db:
            if db.execute("SELECT 1 FROM jobs WHERE id = ?", (str(job_id),)).fetchone() is None:
                raise SessionError("岗位不存在")
            db.execute(
                "INSERT INTO company_notes (id, job_id, title, source_url, excerpt, "
                "observed_on, category, revision, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                (
                    identity,
                    str(job_id),
                    payload.title,
                    payload.source_url,
                    payload.excerpt,
                    payload.observed_on.isoformat(),
                    payload.category,
                    timestamp(),
                ),
            )
            row = db.execute("SELECT * FROM company_notes WHERE id = ?", (identity,)).fetchone()
        log_event(logger, "company_note.saved", node="interview", status="success")
        return self._note_from_row(row)

    def patch_note(self, note_id: UUID, patch: CompanyNotePatch) -> CompanyNote | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM company_notes WHERE id = ?", (str(note_id),)).fetchone()
            if row is None:
                return None
            if row["revision"] != patch.expected_revision:
                raise SessionError("该资料已被更新，请刷新后重试")
            db.execute(
                "UPDATE company_notes SET title = ?, source_url = ?, excerpt = ?, "
                "observed_on = ?, category = ?, revision = revision + 1 WHERE id = ?",
                (
                    patch.title if patch.title is not None else row["title"],
                    patch.source_url if patch.source_url is not None else row["source_url"],
                    patch.excerpt if patch.excerpt is not None else row["excerpt"],
                    patch.observed_on.isoformat() if patch.observed_on else row["observed_on"],
                    patch.category if patch.category is not None else row["category"],
                    str(note_id),
                ),
            )
            fresh = db.execute(
                "SELECT * FROM company_notes WHERE id = ?", (str(note_id),)
            ).fetchone()
        log_event(logger, "company_note.saved", node="interview", status="success")
        return self._note_from_row(fresh)

    def delete_note(self, note_id: UUID) -> bool:
        with self.library.connection() as db:
            deleted = db.execute("DELETE FROM company_notes WHERE id = ?", (str(note_id),)).rowcount
        return bool(deleted)

    @staticmethod
    def _note_from_row(row) -> CompanyNote:
        return CompanyNote(
            id=UUID(row["id"]),
            job_id=UUID(row["job_id"]),
            title=row["title"],
            source_url=row["source_url"],
            excerpt=row["excerpt"],
            observed_on=row["observed_on"],
            category=row["category"],
            revision=row["revision"],
            created_at=row["created_at"],
        )

    # -------------------------------------------------------------- sessions

    def create(self, payload: SessionCreate) -> InterviewSession:
        context = self._resolve_context(payload)
        attempt_id, run_id, job_index, job_id, variant_id, source_label = context
        run = self.library.run(run_id)
        report = run.report
        conditions = run.conditions.get(job_index, [])
        notes = self.list_notes(job_id)
        fact_refs = self._fact_refs_for(variant_id) if variant_id else []
        session_id = uuid4()
        plan = build_plan(
            report,
            job_index,
            session_id=session_id,
            job_id=job_id,
            source_label=source_label,
            variant_id=variant_id,
            fact_refs=fact_refs,
            conditions=conditions,
            company_notes=notes,
        )
        with self.library.connection() as db:
            db.execute(
                "INSERT INTO interview_sessions (id, attempt_id, run_id, job_index, job_id, "
                "variant_id, plan_json, status, revision, debrief_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 1, NULL, ?)",
                (
                    str(session_id),
                    str(attempt_id) if attempt_id else None,
                    str(run_id),
                    job_index,
                    str(job_id),
                    str(variant_id) if variant_id else None,
                    plan.model_dump_json(),
                    timestamp(),
                ),
            )
        log_event(logger, "interview.planned", node="interview", status="success")
        return self.get(session_id)

    def _resolve_context(self, payload: SessionCreate):
        if payload.attempt_id is not None:
            attempt = self._attempt(payload.attempt_id)
            if attempt is None:
                raise SessionError("投递轮次不存在")
            variant_id = attempt["variant_id"]
            if variant_id is None:
                raise SessionError(
                    "该投递未绑定定稿简历版本，请改用 run_id + job_index 创建面试准备"
                )
            variant = ResumeVariantStore(self.library).get(UUID(variant_id))
            if variant is None:
                raise SessionError("投递引用的简历版本已不存在")
            label = f"已投版本：绑定第 {attempt['ordinal']} 轮投递的定稿简历"
            return (
                payload.attempt_id,
                variant.run_id,
                variant.job_index,
                variant.job_id,
                UUID(variant_id),
                label,
            )
        run = self.library.run(payload.run_id)
        if run is None:
            raise SessionError("分析记录不存在")
        if not 0 <= payload.job_index < len(run.jobs):
            raise SessionError("岗位索引无效")
        job = run.jobs[payload.job_index]
        return (
            None,
            payload.run_id,
            payload.job_index,
            job.id,
            None,
            "无实投版本，使用历史报告准备",
        )

    def _attempt(self, attempt_id: UUID):
        with self.library.connection() as db:
            return db.execute(
                "SELECT * FROM application_attempts WHERE id = ?", (str(attempt_id),)
            ).fetchone()

    def _fact_refs_for(self, variant_id: UUID):
        variant = ResumeVariantStore(self.library).get(variant_id)
        return variant.fact_refs if variant else []

    def get(self, session_id: UUID) -> InterviewSession | None:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT * FROM interview_sessions WHERE id = ?", (str(session_id),)
            ).fetchone()
            if row is None:
                return None
            turns = db.execute(
                "SELECT * FROM interview_turns WHERE session_id = ? ORDER BY created_at, id",
                (str(session_id),),
            ).fetchall()
        return self._session_from_rows(row, turns)

    def delete(self, session_id: UUID) -> bool:
        with self.library.connection() as db:
            deleted = db.execute(
                "DELETE FROM interview_sessions WHERE id = ?", (str(session_id),)
            ).rowcount
        return bool(deleted)

    @staticmethod
    def _session_from_rows(row, turns) -> InterviewSession:
        plan = InterviewPlan.model_validate_json(row["plan_json"])
        return InterviewSession(
            id=UUID(row["id"]),
            attempt_id=UUID(row["attempt_id"]) if row["attempt_id"] else None,
            run_id=UUID(row["run_id"]),
            job_index=row["job_index"],
            job_id=UUID(row["job_id"]),
            variant_id=UUID(row["variant_id"]) if row["variant_id"] else None,
            status=row["status"],
            revision=row["revision"],
            plan=plan,
            turns=[InterviewSessionStore._turn_from_row(t) for t in turns],
            debrief=Debrief.model_validate_json(row["debrief_json"])
            if row["debrief_json"]
            else None,
            created_at=row["created_at"],
        )

    @staticmethod
    def _turn_from_row(row) -> InterviewTurn:
        from app.schemas.interview_session import Feedback

        return InterviewTurn(
            id=UUID(row["id"]),
            session_id=UUID(row["session_id"]),
            question_id=row["question_id"],
            answer=row["answer"],
            feedback=Feedback.model_validate_json(row["feedback_json"]),
            created_at=row["created_at"],
        )

    # --------------------------------------------------------------- practice

    def add_answer(self, session_id: UUID, payload: AnswerCreate) -> InterviewTurn:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT * FROM interview_sessions WHERE id = ?", (str(session_id),)
            ).fetchone()
            if row is None:
                raise SessionError("面试会话不存在")
            plan = InterviewPlan.model_validate_json(row["plan_json"])
            question = next(
                (q for q in plan.questions if q.question_id == payload.question_id), None
            )
            if question is None:
                raise SessionError("该题目不属于本会话")
            feedback = feedback_for(question, payload.answer, payload.mode, self.llm)
            identity = str(uuid4())
            db.execute(
                "INSERT INTO interview_turns (id, session_id, question_id, answer, "
                "feedback_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    identity,
                    str(session_id),
                    payload.question_id,
                    payload.answer,
                    feedback.model_dump_json(),
                    timestamp(),
                ),
            )
            turn = db.execute("SELECT * FROM interview_turns WHERE id = ?", (identity,)).fetchone()
        log_event(logger, "interview.answer_recorded", node="interview", status="success")
        return self._turn_from_row(turn)

    def debrief(self, session_id: UUID, payload: Debrief) -> InterviewSession | None:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT * FROM interview_sessions WHERE id = ?", (str(session_id),)
            ).fetchone()
            if row is None:
                return None
            db.execute(
                "UPDATE interview_sessions SET debrief_json = ?, status = 'closed' WHERE id = ?",
                (payload.model_dump_json(), str(session_id)),
            )
            turns = db.execute(
                "SELECT * FROM interview_turns WHERE session_id = ? ORDER BY created_at, id",
                (str(session_id),),
            ).fetchall()
            fresh = db.execute(
                "SELECT * FROM interview_sessions WHERE id = ?", (str(session_id),)
            ).fetchone()
        if payload.save_as_fact is not None:
            DossierStore(self.library).add_fact(payload.save_as_fact)
        if payload.save_as_answer is not None:
            DossierStore(self.library).add_answer(payload.save_as_answer)
        log_event(logger, "interview.debrief_saved", node="interview", status="success")
        return self._session_from_rows(fresh, turns)
