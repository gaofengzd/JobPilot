"""Dossier storage and rules: preferences, project facts and answer memory.

Everything here is deterministic Python; no model is called.  Facts and answers
are single-user and local-only.  Contact details, sensitive answers and raw
material text are never put into a model payload.
"""

import json
import re
from contextlib import nullcontext
from datetime import date
from uuid import UUID, uuid4

from app.core.logging import log_event
from app.schemas.common import EvidenceRef
from app.schemas.dossier import (
    AnswerDraft,
    AnswerEntry,
    AnswerResolution,
    AnswerResolveRequest,
    AnswerUpdate,
    Fact,
    FactCandidate,
    FactContent,
    FactDraft,
    FactRevision,
    FactUpdate,
    ProfileUpdate,
    UserProfile,
)
from app.schemas.library import SavedRun
from app.schemas.workbench import Preferences
from app.services.library import LibraryStore, timestamp

logger = __import__("logging").getLogger("jobpilot")

# Explicit synonym map for question normalisation.  Extend only with clear,
# mutually interchangeable question forms; everything else is whitespace/case
# normalisation so a differently-worded question never silently collides.
_QUESTION_SYNONYMS = {
    "何时能到岗": "到岗时间",
    "最快到岗时间": "到岗时间",
    "什么时候能入职": "到岗时间",
    "期望薪资": "薪资",
    "期望薪水": "薪资",
    "期望月薪": "薪资",
}

# Categories whose value must be filled by the person at application time, not
# stored or sent to a model.
_SENSITIVE_HINTS = ("身份证", "证件号", "健康", "疾病", "婚姻", "生育", "犯罪", "征信")


class RevisionConflict(ValueError):
    def __init__(self, current: int):
        self.current = current
        super().__init__(str(current))


class SourceUnavailable(ValueError):
    pass


def normalize_question(question: str) -> str:
    key = " ".join(question.split()).casefold()
    return _QUESTION_SYNONYMS.get(key, key)


def looks_sensitive(question: str) -> bool:
    return any(hint in question for hint in _SENSITIVE_HINTS)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


class DossierStore:
    def __init__(self, library: LibraryStore):
        self.library = library

    # ------------------------------------------------------------- profile

    def profile(self) -> UserProfile:
        with self.library.connection() as db:
            row = db.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        if row is None:
            return UserProfile(revision=0)
        return UserProfile(
            revision=row["revision"],
            preferences=Preferences.model_validate_json(row["preferences_json"]),
            contact=_contact_from_json(row["contact_json"]),
            target_roles=json.loads(row["target_roles_json"]),
            updated_at=row["updated_at"],
        )

    def save_profile(self, update: ProfileUpdate) -> UserProfile:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT revision FROM user_profile WHERE id = 1").fetchone()
            revision = current["revision"] if current else 0
            if revision != update.expected_revision:
                raise RevisionConflict(revision)
            next_revision = revision + 1
            now = timestamp()
            db.execute(
                "INSERT INTO user_profile (id, revision, preferences_json, contact_json, "
                "target_roles_json, updated_at) VALUES (1, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET revision=excluded.revision, "
                "preferences_json=excluded.preferences_json, contact_json=excluded.contact_json, "
                "target_roles_json=excluded.target_roles_json, updated_at=excluded.updated_at",
                (
                    next_revision,
                    update.preferences.model_dump_json(),
                    update.contact.model_dump_json(),
                    json.dumps(update.target_roles, ensure_ascii=False),
                    now,
                ),
            )
        log_event(
            logger, "dossier.updated", node="dossier", status="success", item_count=next_revision
        )
        return self.profile()

    # --------------------------------------------------------------- facts

    def facts(self, *, include_archived: bool = False) -> list[Fact]:
        query = "SELECT * FROM facts"
        if not include_archived:
            query += " WHERE archived_at IS NULL"
        query += " ORDER BY rowid"
        with self.library.connection() as db:
            rows = db.execute(query).fetchall()
            return [self._fact_from_row(db, row) for row in rows]

    def fact(self, identity: UUID) -> Fact | None:
        with self.library.connection() as db:
            row = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            return self._fact_from_row(db, row) if row else None

    def add_fact(self, draft: FactDraft, *, db=None) -> Fact:
        identity = str(uuid4())
        connection = nullcontext(db) if db is not None else self.library.connection()
        with connection as db:
            self._verify_source(db, draft)
            db.execute(
                "INSERT INTO facts (id, kind, group_id, active_revision, archived_at) "
                "VALUES (?, ?, ?, 1, NULL)",
                (identity, draft.kind, draft.group_id),
            )
            db.execute(
                "INSERT INTO fact_revisions (fact_id, revision, content, source_type, resume_id, "
                "material_id, evidence_json, state, confirmed_at) "
                "VALUES (?, 1, ?, ?, ?, ?, ?, ?, NULL)",
                (
                    identity,
                    draft.content.model_dump_json(),
                    draft.source_type,
                    str(draft.resume_id) if draft.resume_id else None,
                    str(draft.material_id) if draft.material_id else None,
                    draft.evidence.model_dump_json() if draft.evidence else None,
                    "pending",
                ),
            )
            row = db.execute("SELECT * FROM facts WHERE id = ?", (identity,)).fetchone()
            result = self._fact_from_row(db, row)
        log_event(logger, "fact.created", node="dossier", status="success")
        return result

    def update_fact(self, identity: UUID, update: FactUpdate) -> Fact | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            if row is None:
                return None
            if row["archived_at"] is not None:
                raise SourceUnavailable("该事实已归档，不能修改")
            if row["active_revision"] != update.expected_revision:
                raise RevisionConflict(row["active_revision"])
            current = db.execute(
                "SELECT * FROM fact_revisions WHERE fact_id = ? AND revision = ?",
                (str(identity), row["active_revision"]),
            ).fetchone()
            next_revision = row["active_revision"] + 1
            db.execute(
                "INSERT INTO fact_revisions (fact_id, revision, content, source_type, resume_id, "
                "material_id, evidence_json, state, confirmed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                (
                    str(identity),
                    next_revision,
                    update.content.model_dump_json(),
                    current["source_type"],
                    current["resume_id"],
                    current["material_id"],
                    current["evidence_json"],
                    "pending",
                ),
            )
            db.execute(
                "UPDATE facts SET active_revision = ? WHERE id = ?", (next_revision, str(identity))
            )
            fresh = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            result = self._fact_from_row(db, fresh)
        log_event(logger, "fact.updated", node="dossier", status="success")
        return result

    def confirm_fact(self, identity: UUID) -> Fact | None:
        return self._set_state(identity, "confirmed")

    def revoke_fact(self, identity: UUID) -> Fact | None:
        return self._set_state(identity, "revoked")

    def _set_state(self, identity: UUID, state: str) -> Fact | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            if row is None:
                return None
            if row["archived_at"] is not None:
                raise SourceUnavailable("该事实已归档")
            revision = db.execute(
                "SELECT * FROM fact_revisions WHERE fact_id = ? AND revision = ?",
                (str(identity), row["active_revision"]),
            ).fetchone()
            if state == "confirmed":
                self._assert_source_available(db, revision)
            db.execute(
                "UPDATE fact_revisions SET state = ?, confirmed_at = ? "
                "WHERE fact_id = ? AND revision = ?",
                (
                    state,
                    timestamp() if state == "confirmed" else None,
                    str(identity),
                    row["active_revision"],
                ),
            )
            fresh = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            result = self._fact_from_row(db, fresh)
        log_event(logger, f"fact.{state}", node="dossier", status="success")
        return result

    def delete_fact(self, identity: UUID) -> bool:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM facts WHERE id = ?", (str(identity),)).fetchone()
            if row is None:
                return False
            db.execute(
                "UPDATE facts SET archived_at = ? WHERE id = ?", (timestamp(), str(identity))
            )
        log_event(logger, "fact.archived", node="dossier", status="success")
        return True

    # -------------------------------------------------------------- answers

    def answers(self) -> list[AnswerEntry]:
        with self.library.connection() as db:
            rows = db.execute(
                "SELECT * FROM answer_entries WHERE state = 'active' ORDER BY updated_at DESC, id"
            ).fetchall()
        return [self._answer_from_row(row) for row in rows]

    def add_answer(self, draft: AnswerDraft, *, db=None) -> AnswerEntry:
        identity = str(uuid4())
        sensitive = draft.sensitivity == "sensitive" or looks_sensitive(draft.question)
        stored_answer = "" if sensitive else draft.answer
        sensitivity = "sensitive" if sensitive else draft.sensitivity
        now = timestamp()
        connection = nullcontext(db) if db is not None else self.library.connection()
        with connection as db:
            db.execute(
                "INSERT INTO answer_entries (id, question_key, question, answer, scope, scope_ref, "
                "sensitivity, state, revision, valid_until, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 1, ?, ?)",
                (
                    identity,
                    normalize_question(draft.question),
                    draft.question,
                    stored_answer,
                    draft.scope,
                    draft.scope_ref,
                    sensitivity,
                    draft.valid_until.isoformat() if draft.valid_until else None,
                    now,
                ),
            )
            row = db.execute("SELECT * FROM answer_entries WHERE id = ?", (identity,)).fetchone()
            result = self._answer_from_row(row)
        log_event(logger, "answer.saved", node="dossier", status="success")
        return result

    def update_answer(self, identity: UUID, update: AnswerUpdate) -> AnswerEntry | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM answer_entries WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            sensitive = update.sensitivity == "sensitive" or looks_sensitive(row["question"])
            stored_answer = "" if sensitive else update.answer
            db.execute(
                "UPDATE answer_entries SET answer = ?, sensitivity = ?, valid_until = ?, "
                "revision = revision + 1, updated_at = ? WHERE id = ?",
                (
                    stored_answer,
                    "sensitive" if sensitive else update.sensitivity,
                    update.valid_until.isoformat() if update.valid_until else None,
                    timestamp(),
                    str(identity),
                ),
            )
            fresh = db.execute(
                "SELECT * FROM answer_entries WHERE id = ?", (str(identity),)
            ).fetchone()
            result = self._answer_from_row(fresh)
        log_event(logger, "answer.updated", node="dossier", status="success")
        return result

    def delete_answer(self, identity: UUID) -> bool:
        with self.library.connection() as db:
            return bool(
                db.execute("DELETE FROM answer_entries WHERE id = ?", (str(identity),)).rowcount
            )

    def resolve_answer(self, request: AnswerResolveRequest) -> AnswerResolution:
        key = normalize_question(request.question)
        with self.library.connection() as db:
            rows = db.execute(
                "SELECT * FROM answer_entries WHERE question_key = ? AND state = 'active' "
                "ORDER BY updated_at DESC, id DESC",
                (key,),
            ).fetchall()
        if not rows:
            return AnswerResolution(status="missing", question=request.question)
        candidates = self._rank_answers(rows, request)
        if not candidates:
            return AnswerResolution(status="missing", question=request.question)
        distinct = {row["answer"] for row in candidates if row["answer"]}
        if len(distinct) > 1:
            return AnswerResolution(
                status="needs_confirmation",
                question=request.question,
                reason="存在多个相互冲突的回答，请核对后再使用",
            )
        row = candidates[0]
        entry = self._answer_from_row(row)
        if row["sensitivity"] == "sensitive" or not row["answer"]:
            return AnswerResolution(
                status="needs_confirmation",
                question=request.question,
                answer=entry,
                reason="该回答为敏感信息，请在投递时由本人填写",
            )
        if row["valid_until"] and date.fromisoformat(row["valid_until"]) < date.today():
            return AnswerResolution(
                status="needs_confirmation",
                question=request.question,
                answer=entry,
                reason="该回答已过期，请更新后再使用",
            )
        return AnswerResolution(status="resolved", question=request.question, answer=entry)

    @staticmethod
    def _rank_answers(rows, request: AnswerResolveRequest):
        for scope, ref in (
            ("job", str(request.job_id) if request.job_id else None),
            ("company", request.company),
        ):
            if ref:
                tier = [r for r in rows if r["scope"] == scope and r["scope_ref"] == ref]
                if tier:
                    return tier
        general = [r for r in rows if r["scope"] == "general"]
        if general:
            return general
        return []

    # -------------------------------------------------------------- helpers

    def _verify_source(self, db, draft: FactDraft) -> None:
        if draft.source_type == "manual":
            return
        if draft.source_type == "resume":
            self._assert_resume_evidence(db, str(draft.resume_id), draft.group_id, draft.evidence)
        elif draft.source_type == "material":
            self._assert_material_evidence(db, str(draft.material_id), draft.evidence)

    def _assert_source_available(self, db, revision) -> None:
        if revision["source_type"] == "resume" and revision["resume_id"]:
            exists = db.execute(
                "SELECT 1 FROM resumes WHERE id = ?", (revision["resume_id"],)
            ).fetchone()
            if not exists:
                raise SourceUnavailable("原简历版本已删除，请重新核对后再确认")
        if revision["source_type"] == "material" and revision["material_id"]:
            exists = db.execute(
                "SELECT 1 FROM personal_materials WHERE id = ?", (revision["material_id"],)
            ).fetchone()
            if not exists:
                raise SourceUnavailable("个人材料已删除，请重新核对后再确认")

    def _assert_resume_evidence(
        self, db, resume_id: str, group_id: str, evidence: EvidenceRef | None
    ) -> None:
        row = db.execute("SELECT document FROM resumes WHERE id = ?", (resume_id,)).fetchone()
        if row is None:
            raise SourceUnavailable("简历版本不存在")
        if evidence is None:
            return
        document = json.loads(row["document"])
        text = document.get("text") or "\n".join(
            line[1] if isinstance(line, (tuple, list)) else str(line)
            for line in document.get("lines", [])
        )
        if _normalize(evidence.quote) not in _normalize(text):
            raise SourceUnavailable("引文无法在简历原文中定位")
        name = group_id.split(":", 1)[1] if ":" in group_id else group_id
        if name and _normalize(name) not in _normalize(evidence.quote):
            raise SourceUnavailable("引文与事实所属来源不一致")

    def _assert_material_evidence(self, db, material_id: str, evidence: EvidenceRef | None) -> None:
        row = db.execute(
            "SELECT content FROM personal_materials WHERE id = ?", (material_id,)
        ).fetchone()
        if row is None:
            raise SourceUnavailable("个人材料不存在")
        if evidence is None:
            return
        if _normalize(evidence.quote) not in _normalize(row["content"]):
            raise SourceUnavailable("引文无法在材料原文中定位")

    @staticmethod
    def _revision_from_row(row) -> FactRevision:
        return FactRevision(
            fact_id=UUID(row["fact_id"]),
            revision=row["revision"],
            content=FactContent.model_validate_json(row["content"]),
            source_type=row["source_type"],
            resume_id=UUID(row["resume_id"]) if row["resume_id"] else None,
            material_id=UUID(row["material_id"]) if row["material_id"] else None,
            evidence=EvidenceRef.model_validate_json(row["evidence_json"])
            if row["evidence_json"]
            else None,
            state=row["state"],
            confirmed_at=row["confirmed_at"],
        )

    @classmethod
    def _fact_from_row(cls, db, row) -> Fact:
        revisions = [
            cls._revision_from_row(r)
            for r in db.execute(
                "SELECT * FROM fact_revisions WHERE fact_id = ? ORDER BY revision", (row["id"],)
            ).fetchall()
        ]
        current = next(r for r in revisions if r.revision == row["active_revision"])
        return Fact(
            id=UUID(row["id"]),
            kind=row["kind"],
            group_id=row["group_id"],
            active_revision=row["active_revision"],
            archived_at=row["archived_at"],
            current=current,
            revisions=revisions,
        )

    @staticmethod
    def _answer_from_row(row) -> AnswerEntry:
        return AnswerEntry(
            id=UUID(row["id"]),
            question_key=row["question_key"],
            question=row["question"],
            answer=row["answer"],
            scope=row["scope"],
            scope_ref=row["scope_ref"],
            sensitivity=row["sensitivity"],
            state=row["state"],
            revision=row["revision"],
            valid_until=date.fromisoformat(row["valid_until"]) if row["valid_until"] else None,
            updated_at=row["updated_at"],
        )


def _contact_from_json(value: str):
    from app.schemas.dossier import ContactInfo

    return ContactInfo.model_validate_json(value)


def fact_candidates(run: SavedRun) -> list[FactCandidate]:
    """Derive confirmable candidates from a saved report without calling a model."""
    profile = run.report.candidate_profile
    if profile is None:
        return []
    evidence = list(profile.evidence)
    candidates: list[FactCandidate] = []

    def ref_for(*keys: str) -> EvidenceRef | None:
        needles = [_normalize(k) for k in keys if k]
        for item in evidence:
            norm = _normalize(item.quote)
            if any(needle and needle in norm for needle in needles):
                return item
        return None

    for index, project in enumerate(profile.projects):
        group = f"project:{project.name}"
        candidates.append(
            FactCandidate(
                kind="project",
                group_id=group,
                content=FactContent(
                    summary=project.name,
                    technologies=project.technologies,
                    results=project.achievements,
                    notes=project.description,
                ),
                source_type="resume",
                resume_id=run.resume_id,
                evidence=ref_for(project.name),
                provenance=f"candidate_profile.projects[{index}]",
            )
        )
    for index, experience in enumerate(profile.experiences):
        keys = [k for k in (experience.company, experience.role) if k]
        summary = experience.role or experience.company
        if not summary:
            continue
        candidates.append(
            FactCandidate(
                kind="experience",
                group_id=f"experience:{summary}",
                content=FactContent(
                    summary=summary,
                    role=experience.role,
                    start_date=experience.start_date,
                    end_date=experience.end_date,
                    technologies=experience.technologies,
                    results=experience.achievements,
                    notes=experience.description,
                ),
                source_type="resume",
                resume_id=run.resume_id,
                evidence=ref_for(*keys),
                provenance=f"candidate_profile.experiences[{index}]",
            )
        )
    for index, education in enumerate(profile.education):
        summary = education.school or education.degree
        if not summary:
            continue
        candidates.append(
            FactCandidate(
                kind="education",
                group_id=f"education:{summary}",
                content=FactContent(
                    summary=summary,
                    start_date=education.start_date,
                    end_date=education.end_date,
                    notes=education.major,
                ),
                source_type="resume",
                resume_id=run.resume_id,
                evidence=ref_for(education.school, education.major),
                provenance=f"candidate_profile.education[{index}]",
            )
        )
    for index, skill in enumerate(profile.skills):
        candidates.append(
            FactCandidate(
                kind="skill",
                group_id=f"skill:{skill}",
                content=FactContent(summary=skill),
                source_type="resume",
                resume_id=run.resume_id,
                evidence=ref_for(skill),
                provenance=f"candidate_profile.skills[{index}]",
            )
        )
    return candidates
