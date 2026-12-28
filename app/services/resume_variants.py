"""Job-tailored resume variants: deterministic draft, review, finalise, export.

All generation here is deterministic Python.  A variant is built from a saved
analysis (``run_id + job_index``) and the resume version that was active then;
no model is called to build or finalise it.  ``generation_mode=assisted`` is
accepted for forward compatibility but the local path is the only one that
writes a document.
"""

from __future__ import annotations

import hashlib
import json
import logging
from uuid import UUID, uuid4

from app.business.resume_guard import guard_text
from app.core.logging import log_event
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobProfile
from app.schemas.report import ResumeSuggestion
from app.schemas.resume_variant import (
    FactRef,
    GuardResult,
    ResumeBullet,
    ResumeDocument,
    ResumeEntry,
    ResumeSection,
    VariantChange,
    VariantCreate,
    VariantDetail,
    VariantPatch,
    VariantSummary,
)
from app.services.dossier import DossierStore
from app.services.library import LibraryStore, timestamp
from app.utils.resume_files import mentions_term, normalize_text

logger = logging.getLogger("jobpilot")
RULE_VERSION = "resume-guard-1.1"

TEMPLATE_ORDER: dict[str, list[str]] = {
    "general": ["education", "experience", "project", "skill"],
    "tech-first": ["skill", "project", "experience", "education"],
}
SECTION_TITLES = {
    "education": "教育经历",
    "experience": "实习/工作经历",
    "project": "项目经历",
    "skill": "技能",
    "summary": "自我介绍",
}


class VariantError(ValueError):
    """A user-correctable variant problem (mapped to 422/404 by the route)."""


class VariantConflict(ValueError):
    def __init__(self, current: int):
        self.current = current
        super().__init__(str(current))


def _digest(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def _change_source(change: VariantChange) -> str:
    return change.source_text or change.before


def _review_digest(source: str, text: str) -> str:
    return _digest(f"{RULE_VERSION}\n{source}\n{text}")


def visible_document(document: ResumeDocument) -> ResumeDocument:
    visible = document.model_copy(deep=True)
    for section in visible.sections:
        section.entries = [entry for entry in section.entries if not entry.hidden]
    return visible


def build_document(
    candidate: CandidateProfile, job: JobProfile | None, template_id: str
) -> ResumeDocument:
    """Deterministic first draft: education, skills, experiences, projects.

    Projects are ordered by matched required/preferred skills (descending) but
    the original order is preserved for ties.  Entry identity fields live in
    ``protected`` and are never editable.
    """
    sections: list[ResumeSection] = []
    order_keys = TEMPLATE_ORDER.get(template_id, TEMPLATE_ORDER["general"])

    education = ResumeSection(
        section_id="sec-education",
        title=SECTION_TITLES["education"],
        order=order_keys.index("education"),
    )
    for index, item in enumerate(candidate.education):
        heading = item.school or item.degree or "教育"
        entry = ResumeEntry(
            entry_id=f"edu-{index}",
            order=index,
            kind="education",
            heading=heading,
            protected={
                k: v
                for k, v in {
                    "school": item.school,
                    "degree": item.degree,
                    "major": item.major,
                    "start": item.start_date,
                    "end": item.end_date,
                }.items()
                if v
            },
        )
        summary = " · ".join(part for part in (item.degree, item.major) if part)
        if summary:
            entry.bullets = [ResumeBullet(bullet_id=f"edu-{index}-0", order=0, text=summary)]
        education.entries.append(entry)

    skills = ResumeSection(
        section_id="sec-skill", title=SECTION_TITLES["skill"], order=order_keys.index("skill")
    )
    if candidate.skills:
        skills.entries = [
            ResumeEntry(
                entry_id="skill-0",
                order=0,
                kind="skill",
                heading=SECTION_TITLES["skill"],
                bullets=[
                    ResumeBullet(bullet_id="skill-0-0", order=0, text="、".join(candidate.skills))
                ],
            )
        ]

    required = [s.casefold() for s in (job.required_skills if job else [])]
    preferred = [s.casefold() for s in (job.preferred_skills if job else [])]

    def project_rank(project):
        text = " ".join(
            [project.name, project.description, *project.achievements, *project.technologies]
        )
        required_hits = sum(1 for skill in required if mentions_term(text, skill))
        preferred_hits = sum(1 for skill in preferred if mentions_term(text, skill))
        return required_hits, preferred_hits

    ranked_projects = sorted(
        enumerate(candidate.projects),
        key=lambda pair: (project_rank(pair[1])[0], project_rank(pair[1])[1], -pair[0]),
        reverse=True,
    )

    projects = ResumeSection(
        section_id="sec-project", title=SECTION_TITLES["project"], order=order_keys.index("project")
    )
    for position, (original_index, project) in enumerate(ranked_projects):
        entry = ResumeEntry(
            entry_id=f"project-{original_index}",
            order=position,
            kind="project",
            heading=project.name,
            protected={"name": project.name},
        )
        bullets = [a for a in project.achievements] or (
            [project.description] if project.description else []
        )
        entry.bullets = [
            ResumeBullet(bullet_id=f"project-{original_index}-{b}", order=b, text=text)
            for b, text in enumerate(bullets)
        ]
        projects.entries.append(entry)

    experiences = ResumeSection(
        section_id="sec-experience",
        title=SECTION_TITLES["experience"],
        order=order_keys.index("experience"),
    )
    for index, item in enumerate(candidate.experiences):
        heading = " · ".join(part for part in (item.company, item.role) if part) or "经历"
        entry = ResumeEntry(
            entry_id=f"exp-{index}",
            order=index,
            kind="experience",
            heading=heading,
            protected={
                k: v
                for k, v in {
                    "company": item.company,
                    "role": item.role,
                    "start": item.start_date,
                    "end": item.end_date,
                }.items()
                if v
            },
        )
        bullets = [a for a in item.achievements] or ([item.description] if item.description else [])
        entry.bullets = [
            ResumeBullet(bullet_id=f"exp-{index}-{b}", order=b, text=text)
            for b, text in enumerate(bullets)
        ]
        experiences.entries.append(entry)

    for section in (education, skills, projects, experiences):
        if section.entries:
            sections.append(section)
    sections.sort(key=lambda section: section.order)
    return ResumeDocument(sections=sections)


def _locate_bullet(document: ResumeDocument, quote: str):
    needle = normalize_text(quote)
    if not needle:
        return None
    exact = []
    fragments = []
    for section in document.sections:
        for entry in section.entries:
            for bullet in entry.bullets:
                norm = normalize_text(bullet.text)
                if needle == norm:
                    exact.append((entry, bullet))
                elif needle in norm or norm in needle:
                    fragments.append((entry, bullet))
    matches = exact or fragments
    if len(matches) != 1:
        return None
    entry, bullet = matches[0]
    return entry.entry_id, bullet.bullet_id, bullet.text, bullet.locator


def build_changes(
    document: ResumeDocument, suggestions: list[ResumeSuggestion]
) -> list[VariantChange]:
    """Convert existing rewrite suggestions into reviewable changes.

    Only suggestions that map uniquely to a document bullet become changes; the
    rest are skipped rather than fabricated.
    """
    changes: list[VariantChange] = []
    for index, suggestion in enumerate(suggestions):
        located = _locate_bullet(document, suggestion.original_text)
        if located is None:
            continue
        entry_id, bullet_id, source_text, source_locator = located
        guard = guard_text(source_text, suggestion.suggested_text)
        changes.append(
            VariantChange(
                change_id=f"change-{index}",
                entry_id=entry_id,
                bullet_id=bullet_id,
                before=suggestion.original_text,
                after=suggestion.suggested_text,
                reason=suggestion.reason,
                evidence=suggestion.candidate_evidence,
                guard=GuardResult(verdict=guard.verdict, reasons=list(guard.reasons)),
                source_text=source_text,
                source_digest=_digest(source_text),
                source_locator=source_locator,
                rule_version=RULE_VERSION,
            )
        )
    return changes


def _render_markdown(document: ResumeDocument) -> str:
    lines: list[str] = []
    for section in sorted(document.sections, key=lambda s: s.order):
        lines.append(f"## {section.title}")
        for entry in sorted(section.entries, key=lambda e: e.order):
            if entry.hidden:
                continue
            if entry.kind == "skill":
                for bullet in entry.bullets:
                    lines.append(f"- {bullet.text}")
                continue
            lines.append(f"### {entry.heading}")
            meta = " · ".join(entry.protected.values())
            if meta:
                lines.append(f"_{meta}_")
            for bullet in sorted(entry.bullets, key=lambda b: b.order):
                lines.append(f"- {bullet.text}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _render_html(document: ResumeDocument) -> str:
    parts = ['<article class="resume">']
    for section in sorted(document.sections, key=lambda s: s.order):
        parts.append(f"<section><h2>{_escape(section.title)}</h2>")
        for entry in sorted(section.entries, key=lambda e: e.order):
            if entry.hidden:
                continue
            if entry.kind == "skill":
                for bullet in entry.bullets:
                    parts.append(f"<p>{_escape(bullet.text)}</p>")
                continue
            parts.append(f"<h3>{_escape(entry.heading)}</h3>")
            meta = " · ".join(entry.protected.values())
            if meta:
                parts.append(f'<p class="meta">{_escape(meta)}</p>')
            parts.append("<ul>")
            for bullet in sorted(entry.bullets, key=lambda b: b.order):
                parts.append(f"<li>{_escape(bullet.text)}</li>")
            parts.append("</ul>")
        parts.append("</section>")
    parts.append("</article>")
    head = (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        "<title>简历</title></head><body>"
    )
    return head + "".join(parts) + "</body></html>"


def _escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


class ResumeVariantStore:
    def __init__(self, library: LibraryStore):
        self.library = library

    # ------------------------------------------------------------- creation

    def create(self, run_id: UUID, job_index: int, payload: VariantCreate) -> VariantDetail:
        run = self.library.run(run_id)
        if run is None:
            raise VariantError("分析记录不存在")
        if not 0 <= job_index < len(run.jobs):
            raise VariantError("岗位索引无效")
        candidate = run.report.candidate_profile
        if candidate is None:
            raise VariantError("该分析未生成候选人画像，无法定制简历")
        job = run.jobs[job_index]
        job_profile = next(
            (item for item in run.report.job_profiles if item.job_index == job_index), None
        )
        resume = self.library.resume(run.resume_id)
        if resume is None:
            raise VariantError("原简历版本已删除，请重新上传后再定制")
        _, resume_document = resume

        self._validate_fact_refs(payload.fact_refs)

        document = build_document(candidate, job_profile, payload.template_id)
        self._append_fact_entries(document, payload.fact_refs, payload.template_id)
        suggestions = self._suggestions_for(run, job_index)
        changes = build_changes(document, suggestions)

        identity = str(uuid4())
        now = timestamp()
        jd_digest = _digest(job.text)
        source_digest = _digest(resume_document.text)
        with self.library.connection() as db:
            db.execute(
                "INSERT INTO resume_variants (id, parent_id, run_id, job_index, job_id, "
                "resume_id, jd_digest, source_digest, state, revision, created_at, finalized_at) "
                "VALUES (?, NULL, ?, ?, ?, ?, ?, ?, 'draft', 1, ?, NULL)",
                (
                    identity,
                    str(run_id),
                    job_index,
                    str(job.id),
                    str(run.resume_id),
                    jd_digest,
                    source_digest,
                    now,
                ),
            )
            self._insert_revision(db, identity, 1, document, changes, payload, now)
        return self.get(identity)

    def _append_fact_entries(
        self, document: ResumeDocument, refs: list[FactRef], template_id: str
    ) -> None:
        dossier = DossierStore(self.library)
        section_kind = {
            "project": "project",
            "achievement": "project",
            "experience": "experience",
            "education": "education",
            "skill": "skill",
        }
        for ref in refs:
            fact = dossier.fact(ref.fact_id)
            if fact is None:
                continue
            kind = section_kind[fact.kind]
            section = next(
                (item for item in document.sections if item.section_id == f"sec-{kind}"), None
            )
            if section is None:
                section = ResumeSection(
                    section_id=f"sec-{kind}",
                    title=SECTION_TITLES[kind],
                    order=TEMPLATE_ORDER[template_id].index(kind),
                    entries=[],
                )
                document.sections.append(section)
            revision = fact.current
            entry = ResumeEntry(
                entry_id=f"fact-{fact.id}-{ref.revision}",
                order=len(section.entries),
                kind=kind,
                heading=fact.group_id,
                protected={
                    "fact_id": str(fact.id),
                    "revision": str(ref.revision),
                    "source_type": revision.source_type,
                },
                bullets=[
                    ResumeBullet(
                        bullet_id=f"fact-{fact.id}-{ref.revision}-0",
                        order=0,
                        text=revision.content.summary,
                        locator=revision.evidence.locator if revision.evidence else None,
                    )
                ],
            )
            section.entries.append(entry)
        document.sections.sort(key=lambda item: item.order)

    def _suggestions_for(self, run, job_index: int) -> list[ResumeSuggestion]:
        detail = run.detail_reports.get(job_index)
        if detail is not None and detail.resume_suggestions:
            return detail.resume_suggestions
        return run.report.resume_suggestions

    def _validate_fact_refs(self, refs: list[FactRef]) -> None:
        if not refs:
            return
        dossier = DossierStore(self.library)
        for ref in refs:
            fact = dossier.fact(ref.fact_id)
            if fact is None or fact.archived_at is not None:
                raise VariantError("引用了不存在或已归档的事实")
            if fact.current.state != "confirmed" or fact.current.revision != ref.revision:
                raise VariantError("引用的事实尚未确认或版本已变化")

    @staticmethod
    def _insert_revision(db, identity, revision, document, changes, payload, now) -> None:
        db.execute(
            "INSERT INTO variant_revisions (variant_id, revision, document_json, changes_json, "
            "fact_refs_json, template_id, digest, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                identity,
                revision,
                document.model_dump_json(),
                json.dumps(
                    [change.model_dump(mode="json") for change in changes], ensure_ascii=False
                ),
                json.dumps(
                    [ref.model_dump(mode="json") for ref in payload.fact_refs], ensure_ascii=False
                ),
                payload.template_id,
                _digest(document.model_dump_json()),
                now,
            ),
        )

    # --------------------------------------------------------------- reads

    def list(self, job_id: UUID | None = None) -> list[VariantSummary]:
        query = "SELECT * FROM resume_variants"
        params: tuple = ()
        if job_id is not None:
            query += " WHERE job_id = ?"
            params = (str(job_id),)
        query += " ORDER BY created_at DESC, id"
        with self.library.connection() as db:
            rows = db.execute(query, params).fetchall()
        return [self._summary_from_row(row) for row in rows]

    def get(self, identity: UUID) -> VariantDetail | None:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT * FROM resume_variants WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            revision = db.execute(
                "SELECT * FROM variant_revisions WHERE variant_id = ? AND revision = ?",
                (str(identity), row["revision"]),
            ).fetchone()
        if revision is None:
            return None
        return self._detail_from_rows(row, revision)

    @staticmethod
    def _summary_from_row(row) -> VariantSummary:
        return VariantSummary(
            id=UUID(row["id"]),
            parent_id=UUID(row["parent_id"]) if row["parent_id"] else None,
            run_id=UUID(row["run_id"]),
            job_index=row["job_index"],
            job_id=UUID(row["job_id"]),
            resume_id=UUID(row["resume_id"]),
            jd_digest=row["jd_digest"],
            source_digest=row["source_digest"],
            state=row["state"],
            revision=row["revision"],
            created_at=row["created_at"],
            finalized_at=row["finalized_at"],
        )

    @staticmethod
    def _detail_from_rows(row, revision) -> VariantDetail:
        document = ResumeDocument.model_validate_json(revision["document_json"])
        changes = [
            VariantChange.model_validate(item) for item in json.loads(revision["changes_json"])
        ]
        fact_refs = [
            FactRef.model_validate(item) for item in json.loads(revision["fact_refs_json"])
        ]
        base = ResumeVariantStore._summary_from_row(row)
        return VariantDetail(
            **base.model_dump(),
            document=document,
            changes=changes,
            fact_refs=fact_refs,
            template_id=revision["template_id"],
        )

    # ------------------------------------------------------------- review

    def patch(self, identity: UUID, patch: VariantPatch) -> VariantDetail:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM resume_variants WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            if row["state"] == "approved":
                raise VariantError("已定稿的版本不能修改，请用「重新定制」创建新草稿")
            if row["revision"] != patch.expected_revision:
                raise VariantConflict(row["revision"])
            revision = db.execute(
                "SELECT * FROM variant_revisions WHERE variant_id = ? AND revision = ?",
                (str(identity), row["revision"]),
            ).fetchone()
            detail = self._detail_from_rows(row, revision)

            document = detail.document.model_copy(deep=True)
            changes = [change.model_copy(deep=True) for change in detail.changes]
            change_by_id = {change.change_id: change for change in changes}
            bullets = {
                bullet.bullet_id: bullet
                for section in document.sections
                for entry in section.entries
                for bullet in entry.bullets
            }

            for operation in patch.operations:
                self._apply_operation(operation, document, changes, change_by_id, bullets)

            next_revision = row["revision"] + 1
            now = timestamp()
            db.execute(
                "UPDATE resume_variants SET revision = ? WHERE id = ?",
                (next_revision, str(identity)),
            )
            payload = VariantCreate(
                fact_refs=detail.fact_refs,
                template_id=detail.template_id,
                generation_mode="local",
            )
            self._insert_revision(db, str(identity), next_revision, document, changes, payload, now)
        return self.get(identity)

    def _apply_operation(self, operation, document, changes, change_by_id, bullets) -> None:
        op = operation.op
        if op in ("accept", "accept_edited", "reject", "edit"):
            change = change_by_id.get(operation.change_id)
            if change is None:
                raise VariantError("变更不存在")
            source = _change_source(change)
            if op == "accept":
                target = change.after
                change.decision = "accepted"
            elif op == "accept_edited":
                if change.edited_text is None:
                    raise VariantError("当前没有可保留的编辑稿")
                target = bullets[change.bullet_id].text
                change.decision = "accepted"
            elif op == "reject":
                target = source
                change.decision = "rejected"
                change.confirmation_digest = None
            else:
                target = operation.edited_text
                change.decision = "edited"
                change.edited_text = operation.edited_text
                change.confirmation_digest = None
            guard = guard_text(source, target)
            change.guard = GuardResult(verdict=guard.verdict, reasons=list(guard.reasons))
            if guard.verdict == "block" and op != "reject":
                log_event(logger, "variant.approval_rejected", node="variants", status="rejected")
                raise VariantError("最终正文存在事实冲突：" + "；".join(guard.reasons))
            if op in ("accept", "accept_edited") and guard.verdict == "needs_confirmation":
                if not operation.confirm:
                    raise VariantError("该变更需要本人确认当前正文后才能接受")
                change.confirmation_digest = _review_digest(source, target)
            bullets[change.bullet_id].text = target
            log_event(logger, "variant.review_checked", node="variants", status=guard.verdict)
            return
        entry = self._find_entry(document, operation.entry_id)
        if entry is None:
            raise VariantError("条目不存在")
        if op == "reorder":
            entry.order = operation.order
        elif op == "hide":
            entry.hidden = True
        elif op == "restore":
            entry.hidden = False

    @staticmethod
    def _find_entry(document: ResumeDocument, entry_id: str) -> ResumeEntry | None:
        for section in document.sections:
            for entry in section.entries:
                if entry.entry_id == entry_id:
                    return entry
        return None

    # ------------------------------------------------------------ finalise

    def approve(self, identity: UUID, expected_revision: int | None = None) -> VariantDetail:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM resume_variants WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            if row["state"] == "approved":
                return self.get(identity)
            if row["state"] == "archived":
                raise VariantError("已归档的版本不能定稿")
            if expected_revision is not None and row["revision"] != expected_revision:
                raise VariantConflict(row["revision"])
            revision = db.execute(
                "SELECT * FROM variant_revisions WHERE variant_id = ? AND revision = ?",
                (str(identity), row["revision"]),
            ).fetchone()
            detail = self._detail_from_rows(row, revision)
            self._validate_fact_refs(detail.fact_refs)
            bullets = {
                bullet.bullet_id: bullet
                for section in detail.document.sections
                for entry in section.entries
                for bullet in entry.bullets
            }
            for change in detail.changes:
                if change.decision == "pending":
                    raise VariantError("仍有待审核的变更，请先逐条处理")
                source = _change_source(change)
                final_text = bullets[change.bullet_id].text
                guard = guard_text(source, final_text)
                if guard.verdict == "block" and change.decision != "rejected":
                    log_event(
                        logger, "variant.approval_rejected", node="variants", status="rejected"
                    )
                    raise VariantError("最终正文未通过事实校验：" + "；".join(guard.reasons))
                if (
                    guard.verdict == "needs_confirmation"
                    and change.decision != "rejected"
                    and change.confirmation_digest != _review_digest(source, final_text)
                ):
                    raise VariantError("仍有需要本人确认的当前正文")
            now = timestamp()
            db.execute(
                "UPDATE resume_variants SET state = 'approved', finalized_at = ? WHERE id = ?",
                (now, str(identity)),
            )
        return self.get(identity)

    def fork(self, identity: UUID) -> VariantDetail:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM resume_variants WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            if row["state"] != "approved":
                raise VariantError("只有已定稿的版本才能重新定制")
            revision = db.execute(
                "SELECT * FROM variant_revisions WHERE variant_id = ? AND revision = ?",
                (str(identity), row["revision"]),
            ).fetchone()
            new_id = str(uuid4())
            now = timestamp()
            db.execute(
                "INSERT INTO resume_variants (id, parent_id, run_id, job_index, job_id, "
                "resume_id, jd_digest, source_digest, state, revision, created_at, finalized_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', 1, ?, NULL)",
                (
                    new_id,
                    str(identity),
                    row["run_id"],
                    row["job_index"],
                    row["job_id"],
                    row["resume_id"],
                    row["jd_digest"],
                    row["source_digest"],
                    now,
                ),
            )
            document = ResumeDocument.model_validate_json(revision["document_json"])
            db.execute(
                "INSERT INTO variant_revisions (variant_id, revision, document_json, changes_json, "
                "fact_refs_json, template_id, digest, created_at) "
                "VALUES (?, 1, ?, '[]', ?, ?, ?, ?)",
                (
                    new_id,
                    document.model_dump_json(),
                    revision["fact_refs_json"],
                    revision["template_id"],
                    _digest(document.model_dump_json()),
                    now,
                ),
            )
        return self.get(new_id)

    # -------------------------------------------------------------- export

    def export(self, identity: UUID, fmt: str) -> tuple[bytes, str, str]:
        detail = self.get(identity)
        if detail is None:
            raise VariantError("版本不存在")
        if detail.state != "approved":
            raise VariantError("只有已定稿的版本才能导出")
        document = visible_document(detail.document)
        log_event(logger, "variant.export_checked", node="variants", status=fmt)
        if fmt == "md":
            return (
                _render_markdown(document).encode("utf-8"),
                "text/markdown; charset=utf-8",
                "resume.md",
            )
        if fmt == "json":
            data = {
                "variant_id": str(detail.id),
                "job_id": str(detail.job_id),
                "template": detail.template_id,
                "document": document.model_dump(mode="json"),
            }
            return (
                json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
                "application/json",
                "resume.json",
            )
        if fmt == "html":
            return _render_html(document).encode("utf-8"), "text/html; charset=utf-8", "resume.html"
        if fmt == "docx":
            try:
                from .resume_docx import render_docx  # local import to keep the dep optional
            except ImportError:
                raise VariantError("未安装 python-docx，暂不支持 Word 导出") from None
            return (
                render_docx(document),
                ("application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                "resume.docx",
            )
        raise VariantError("不支持的导出格式")

    # ------------------------------------------------------------- delete

    def delete(self, identity: UUID) -> bool:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT state FROM resume_variants WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return False
            if row["state"] == "draft":
                return bool(
                    db.execute(
                        "DELETE FROM resume_variants WHERE id = ?", (str(identity),)
                    ).rowcount
                )
            db.execute(
                "UPDATE resume_variants SET state = 'archived' WHERE id = ?", (str(identity),)
            )
            return True
