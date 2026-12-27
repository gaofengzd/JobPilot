"""Application kit storage and assembly (R11.5–11.8)."""

from __future__ import annotations

import io
import json
import re
import zipfile
from uuid import UUID, uuid4

from app.agents.application_writer import ApplicationWriter
from app.business.application_writer import WriterContext
from app.schemas.application_kit import (
    ApplicationKit,
    KitCreate,
    KitItem,
    KitItemPatch,
)
from app.schemas.dossier import AnswerEntry
from app.services.dossier import DossierStore
from app.services.library import LibraryStore, timestamp
from app.services.resume_variants import ResumeVariantStore

CHANNEL_FILENAMES = {
    "greeting": "greeting.txt",
    "email": "email.txt",
    "cover_letter": "cover_letter.md",
    "qa": "qa.txt",
}


class KitError(ValueError):
    """A user-correctable kit problem (mapped to 422/404 by the route)."""


class KitConflict(ValueError):
    def __init__(self, current: int):
        self.current = current
        super().__init__(str(current))


class ApplicationKitStore:
    def __init__(self, library: LibraryStore, llm=None) -> None:
        self.library = library
        self.writer = ApplicationWriter(llm)

    # ------------------------------------------------------------- creation

    def create(self, run_id: UUID, job_index: int, payload: KitCreate) -> ApplicationKit:
        run = self.library.run(run_id)
        if run is None:
            raise KitError("分析记录不存在")
        if not 0 <= job_index < len(run.jobs):
            raise KitError("岗位索引无效")
        job = run.jobs[job_index]
        job_profile = next(
            (item for item in run.report.job_profiles if item.job_index == job_index), None
        )
        title = (job_profile.title if job_profile else None) or job.title or ""

        variant = None
        if payload.variant_id is not None:
            variant = ResumeVariantStore(self.library).get(payload.variant_id)
            if variant is None:
                raise KitError("引用的简历版本不存在")
            if (
                variant.job_id != job.id
                or variant.run_id != run.id
                or variant.job_index != job_index
            ):
                raise KitError("简历版本与岗位或分析不一致")
            if variant.state != "approved":
                raise KitError("只有已定稿的版本才能生成投递材料")
            if variant.revision != payload.variant_revision:
                raise KitError("简历版本已变化，请刷新后重试")

        fact_refs = self._confirmed_fact_refs(payload.selected_fact_refs)
        fact_texts = self._fact_texts(fact_refs)
        answers = self._confirmed_answers(payload.selected_answer_ids)

        ctx = WriterContext(
            job_title=title,
            company=job.company or (job_profile.company if job_profile else None),
            source_url=job.source,
            fact_texts=fact_texts,
            answers=answers,
            questions=list(payload.questions),
        )

        identity = str(uuid4())
        now = timestamp()
        items: list[KitItem] = []
        sort = 0
        for channel in payload.channels:
            bodies = self.writer.polish(channel, ctx, request_id=str(uuid4()))
            for body, missing in bodies:
                items.append(self._make_item(channel, body, missing, fact_refs, sort))
                sort += 1

        with self.library.connection() as db:
            db.execute(
                "INSERT INTO application_kits (id, run_id, job_index, job_id, variant_id, "
                "variant_revision, revision, state, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, "
                "'draft', ?)",
                (
                    identity,
                    str(run_id),
                    job_index,
                    str(job.id),
                    str(payload.variant_id) if payload.variant_id else None,
                    payload.variant_revision,
                    now,
                ),
            )
            for position, item in enumerate(items):
                db.execute(
                    "INSERT INTO kit_items (id, kit_id, kind, body, fact_refs_json, status, "
                    "needs_confirmation_json, revision, sort) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                    (
                        item.item_id,
                        identity,
                        item.kind,
                        item.body,
                        json.dumps([r.model_dump(mode="json") for r in item.fact_refs]),
                        item.status,
                        json.dumps(item.needs_confirmation, ensure_ascii=False),
                        position,
                    ),
                )
        return self.get(identity)

    @staticmethod
    def _make_item(channel, body, missing, fact_refs, sort) -> KitItem:
        if not body.strip():
            status = "failed"
        elif missing:
            status = "needs_confirmation"
        else:
            status = "ready"
        return KitItem(
            item_id=f"{channel}-{sort}",
            kind=channel,
            body=body,
            fact_refs=list(fact_refs),
            status=status,
            needs_confirmation=list(missing),
            revision=1,
        )

    def _confirmed_fact_refs(self, refs):
        if not refs:
            return []
        dossier = DossierStore(self.library)
        result = []
        for ref in refs:
            fact = dossier.fact(ref.fact_id)
            if fact is None or fact.archived_at is not None:
                raise KitError("引用了不存在或已归档的事实")
            if fact.current.state != "confirmed" or fact.current.revision != ref.revision:
                raise KitError("引用的事实尚未确认或版本已变化")
            result.append(ref)
        return result

    def _fact_texts(self, refs) -> list[str]:
        dossier = DossierStore(self.library)
        texts: list[str] = []
        for ref in refs:
            fact = dossier.fact(ref.fact_id)
            if fact is None:
                continue
            revision = fact.current
            if revision.evidence:
                texts.append(revision.evidence.quote)
            else:
                texts.append(revision.content.summary)
        return texts

    def _confirmed_answers(self, answer_ids: list[UUID]) -> dict[str, str]:
        dossier = DossierStore(self.library)
        result: dict[str, str] = {}
        for identity in answer_ids:
            entry = self._answer(dossier, identity)
            if entry is None:
                raise KitError("引用的常用回答不存在")
            if entry.sensitivity == "sensitive" or not entry.answer:
                continue
            result[entry.question] = entry.answer
        return result

    @staticmethod
    def _answer(dossier: DossierStore, identity: UUID) -> AnswerEntry | None:
        for entry in dossier.answers():
            if entry.id == identity:
                return entry
        return None

    # ---------------------------------------------------------------- reads

    def get(self, identity: UUID) -> ApplicationKit | None:
        with self.library.connection() as db:
            row = db.execute(
                "SELECT * FROM application_kits WHERE id = ?", (str(identity),)
            ).fetchone()
            if row is None:
                return None
            items = db.execute(
                "SELECT * FROM kit_items WHERE kit_id = ? ORDER BY sort, id", (str(identity),)
            ).fetchall()
        return self._from_rows(row, items)

    def list(self, run_id: UUID | None = None, job_id: UUID | None = None) -> list[ApplicationKit]:
        query = "SELECT * FROM application_kits"
        params: tuple = ()
        if run_id is not None:
            query += " WHERE run_id = ?"
            params = (str(run_id),)
        if job_id is not None:
            query += (" AND " if " WHERE " in query else " WHERE ") + "job_id = ?"
            params = params + (str(job_id),)
        query += " ORDER BY created_at DESC, id"
        with self.library.connection() as db:
            rows = db.execute(query, params).fetchall()
            result = []
            for row in rows:
                items = db.execute(
                    "SELECT * FROM kit_items WHERE kit_id = ? ORDER BY sort, id", (row["id"],)
                ).fetchall()
                result.append(self._from_rows(row, items))
        return result

    @staticmethod
    def _from_rows(row, item_rows) -> ApplicationKit:
        items = []
        for item in item_rows:
            items.append(
                KitItem(
                    item_id=item["id"],
                    kind=item["kind"],
                    body=item["body"],
                    fact_refs=json.loads(item["fact_refs_json"]),
                    status=item["status"],
                    needs_confirmation=json.loads(item["needs_confirmation_json"]),
                    revision=item["revision"],
                )
            )
        return ApplicationKit(
            id=UUID(row["id"]),
            run_id=UUID(row["run_id"]),
            job_index=row["job_index"],
            job_id=UUID(row["job_id"]),
            variant_id=UUID(row["variant_id"]) if row["variant_id"] else None,
            variant_revision=row["variant_revision"],
            revision=row["revision"],
            state=row["state"],
            created_at=row["created_at"],
            items=items,
        )

    # -------------------------------------------------------------- editing

    def patch_item(self, kit_id: UUID, item_id: str, patch: KitItemPatch) -> ApplicationKit | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            kit = db.execute(
                "SELECT * FROM application_kits WHERE id = ?", (str(kit_id),)
            ).fetchone()
            if kit is None:
                return None
            if kit["state"] == "approved":
                raise KitError("已定稿的材料包不能修改")
            item = db.execute(
                "SELECT * FROM kit_items WHERE kit_id = ? AND id = ?",
                (str(kit_id), item_id),
            ).fetchone()
            if item is None:
                raise KitError("材料条目不存在")
            if item["revision"] != patch.expected_revision:
                raise KitConflict(item["revision"])
            body = patch.body.strip()
            status = "ready" if body else "failed"
            db.execute(
                "UPDATE kit_items SET body = ?, status = ?, revision = revision + 1 "
                "WHERE kit_id = ? AND id = ?",
                (body, status, str(kit_id), item_id),
            )
            db.execute(
                "UPDATE application_kits SET revision = revision + 1 WHERE id = ?",
                (str(kit_id),),
            )
        return self.get(kit_id)

    def approve(self, kit_id: UUID) -> ApplicationKit | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            kit = db.execute(
                "SELECT * FROM application_kits WHERE id = ?", (str(kit_id),)
            ).fetchone()
            if kit is None:
                return None
            items = db.execute(
                "SELECT * FROM kit_items WHERE kit_id = ?", (str(kit_id),)
            ).fetchall()
            if any(item["status"] == "failed" for item in items):
                raise KitError("仍有失败的条目，请先补充必要信息")
            db.execute(
                "UPDATE application_kits SET state = 'approved' WHERE id = ?", (str(kit_id),)
            )
        return self.get(kit_id)

    # -------------------------------------------------------------- export

    def export(self, kit_id: UUID) -> tuple[bytes, str, str]:
        kit = self.get(kit_id)
        if kit is None:
            raise KitError("材料包不存在")
        if kit.state != "approved":
            raise KitError("只有已定稿的材料包才能导出")
        ready = [item for item in kit.items if item.status == "ready"]
        if not ready:
            raise KitError("没有可导出的正式条目")
        buffer = io.BytesIO()
        seen: set[str] = set()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in ready:
                filename = _safe_filename(item)
                if filename in seen:
                    filename = f"{len(seen)}-{filename}"
                seen.add(filename)
                archive.writestr(filename, item.body.encode("utf-8"))
            manifest = {
                "kit_id": str(kit.id),
                "job_title": "",
                "variant_id": str(kit.variant_id) if kit.variant_id else None,
                "variant_revision": kit.variant_revision,
                "items": sorted(seen),
            }
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        return buffer.getvalue(), "application/zip", "application-kit.zip"


def _safe_filename(item: KitItem) -> str:
    base = CHANNEL_FILENAMES.get(item.kind, "item.txt")
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if base in {"", ".", ".."} or ".." in base.split("/"):
        return "item.txt"
    return base
