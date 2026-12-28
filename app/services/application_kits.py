"""Application kit storage and assembly (R11.5–11.8)."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import zipfile
from uuid import UUID, uuid4

from app.agents.application_writer import ApplicationWriter
from app.business.application_writer import WriterContext, build_bodies
from app.core.logging import log_event
from app.schemas.application_kit import (
    AnswerRef,
    ApplicationKit,
    KitApproval,
    KitCreate,
    KitItem,
    KitItemPatch,
)
from app.schemas.dossier import AnswerEntry, AnswerResolveRequest
from app.services.dossier import DossierStore
from app.services.library import LibraryStore, timestamp
from app.services.resume_variants import ResumeVariantStore

logger = logging.getLogger("jobpilot")

PLACEHOLDER_RE = re.compile(r"请本人补充|\[?待补充|待确认")

CHANNEL_FILENAMES = {
    "greeting": "greeting.txt",
    "email": "email.txt",
    "cover_letter": "cover_letter.md",
    "qa": "qa.txt",
}


class KitError(ValueError):
    """A user-correctable kit problem (mapped to 422/404 by the route)."""


class KitOperationConflict(ValueError):
    pass


class KitConflict(ValueError):
    def __init__(self, current: int):
        self.current = current
        super().__init__(str(current))


class ApplicationKitStore:
    def __init__(self, library: LibraryStore, llm=None, llm_factory=None) -> None:
        self.library = library
        self.llm = llm
        self.llm_factory = llm_factory

    # ------------------------------------------------------------- creation

    def create(
        self, run_id: UUID, job_index: int, payload: KitCreate, *, request_id: str | None = None
    ) -> ApplicationKit:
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
        selected_keys = {(ref.fact_id, ref.revision) for ref in fact_refs}
        send_keys = {(ref.fact_id, ref.revision) for ref in payload.send_fact_refs}
        if not send_keys <= selected_keys:
            raise KitError("允许发送的事实必须是本次所选事实的子集")
        fact_texts = self._fact_texts(fact_refs)
        company = job.company or (job_profile.company if job_profile else None)
        answers, answer_refs = self._confirmed_answers(payload, job.id, company)

        ctx = WriterContext(
            job_title=title,
            company=company,
            source_url=job.source,
            fact_texts=fact_texts,
            answers=answers,
            questions=list(payload.questions),
        )
        writer = None
        effective_mode = "local"
        degraded_reason = None
        if payload.mode == "assisted":
            if not payload.model_authorized:
                degraded_reason = "未授权本次模型辅助，已使用本地模板"
            else:
                try:
                    llm = self.llm or (self.llm_factory() if self.llm_factory else None)
                    if llm is None:
                        degraded_reason = "模型不可用，已使用本地模板"
                    else:
                        writer = ApplicationWriter(llm)
                        effective_mode = "assisted"
                except Exception as exc:
                    degraded_reason = "模型初始化失败，已使用本地模板"
                    log_event(
                        logger,
                        "generation.local_fallback",
                        node="kits",
                        status="degraded",
                        error_type=type(exc).__name__,
                    )
        log_event(logger, "generation.mode_selected", node="kits", status=effective_mode)
        model_ctx = WriterContext(
            job_title=title,
            company=company,
            source_url=job.source,
            fact_texts=self._fact_texts(payload.send_fact_refs),
            answers=answers,
            questions=list(payload.questions),
        )
        operation_digest = hashlib.sha256(
            json.dumps(
                {
                    "run_id": str(run_id),
                    "job_index": job_index,
                    "payload": payload.model_dump(mode="json", exclude={"operation_id"}),
                },
                ensure_ascii=False,
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        replayed = self._reserve_operation(payload.operation_id, operation_digest)
        if replayed is not None:
            return replayed
        identity = str(uuid4())
        now = timestamp()
        items: list[KitItem] = []
        sort = 0
        for channel in payload.channels:
            if writer is None:
                bodies = build_bodies(channel, ctx)
            else:
                bodies = writer.polish(
                    channel, model_ctx, request_id=request_id or "kit", fallback_ctx=ctx
                )
                if not writer.last_used_model:
                    effective_mode = "local"
                    degraded_reason = "模型输出未通过校验，已使用本地模板"
            for body, missing in bodies:
                items.append(self._make_item(channel, body, missing, fact_refs, sort, answer_refs))
                sort += 1

        with self.library.connection() as db:
            db.execute(
                "INSERT INTO application_kits (id, run_id, job_index, job_id, variant_id, "
                "variant_revision, revision, state, created_at, requested_mode, effective_mode, "
                "degraded_reason) VALUES (?, ?, ?, ?, ?, ?, 1, 'draft', ?, ?, ?, ?)",
                (
                    identity,
                    str(run_id),
                    job_index,
                    str(job.id),
                    str(payload.variant_id) if payload.variant_id else None,
                    payload.variant_revision,
                    now,
                    payload.mode,
                    effective_mode,
                    degraded_reason,
                ),
            )
            for position, item in enumerate(items):
                db.execute(
                    "INSERT INTO kit_items (id, kit_id, kind, body, fact_refs_json, status, "
                    "needs_confirmation_json, revision, sort, answer_refs_json, question) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
                    (
                        item.item_id,
                        identity,
                        item.kind,
                        item.body,
                        json.dumps([r.model_dump(mode="json") for r in item.fact_refs]),
                        item.status,
                        json.dumps(item.needs_confirmation, ensure_ascii=False),
                        position,
                        json.dumps([r.model_dump(mode="json") for r in item.answer_refs]),
                        item.question,
                    ),
                )
            if payload.operation_id:
                db.execute(
                    "UPDATE generation_operations SET resource_id = ?, state = 'completed' "
                    "WHERE operation_type = 'kit' AND operation_id = ?",
                    (identity, payload.operation_id),
                )
        log_event(logger, "kit.generated", node="kits", status="success")
        return self.get(identity)

    def _reserve_operation(
        self, operation_id: str | None, request_digest: str
    ) -> ApplicationKit | None:
        if not operation_id:
            return None
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM generation_operations WHERE operation_type = 'kit' "
                "AND operation_id = ?",
                (operation_id,),
            ).fetchone()
            if row is not None:
                if row["request_digest"] != request_digest:
                    raise KitOperationConflict("同一操作标识对应了不同请求")
                if row["resource_id"]:
                    return self.get(UUID(row["resource_id"]))
                raise KitOperationConflict("该操作仍在进行中，请先查询结果")
            db.execute(
                "INSERT INTO generation_operations (operation_type, operation_id, "
                "request_digest, resource_id, state, created_at) "
                "VALUES ('kit', ?, ?, NULL, 'running', ?)",
                (operation_id, request_digest, timestamp()),
            )
        return None

    @staticmethod
    def _make_item(channel, body, missing, fact_refs, sort, answer_refs=()) -> KitItem:
        if not body.strip():
            status = "failed"
        elif missing:
            status = "needs_confirmation"
        else:
            status = "ready"
        question = None
        if channel == "qa" and body.startswith("问："):
            question = body.split("\n", 1)[0][2:]
        return KitItem(
            item_id=str(uuid4()),
            kind=channel,
            body=body,
            fact_refs=list(fact_refs),
            answer_refs=list(answer_refs),
            question=question,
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

    def _confirmed_answers(
        self, payload: KitCreate, job_id: UUID, company: str | None
    ) -> tuple[dict[str, str], list[AnswerRef]]:
        dossier = DossierStore(self.library)
        requested = [(identity, None) for identity in payload.selected_answer_ids]
        requested.extend((ref.answer_id, ref.revision) for ref in payload.answer_refs)
        result: dict[str, str] = {}
        refs: list[AnswerRef] = []
        seen: dict[UUID, int | None] = {}
        for identity, expected_revision in requested:
            if identity in seen and seen[identity] != expected_revision:
                raise KitError("同一回答引用了不同修订")
            seen[identity] = expected_revision
            entry = self._answer(dossier, identity)
            if entry is None:
                raise KitError("引用的常用回答不存在")
            resolution = dossier.resolve_answer(
                AnswerResolveRequest(question=entry.question, job_id=job_id, company=company)
            )
            resolved = resolution.answer
            if resolution.status != "resolved" or resolved is None or resolved.id != identity:
                log_event(logger, "dossier.reference_rejected", node="kits", status="rejected")
                raise KitError(resolution.reason or "回答不属于当前岗位或公司，请重新确认")
            if expected_revision is not None and resolved.revision != expected_revision:
                raise KitError("回答修订已变化，请刷新后重新选择")
            if resolved.id in {ref.answer_id for ref in refs}:
                continue
            result[resolved.question] = resolved.answer
            refs.append(AnswerRef(answer_id=resolved.id, revision=resolved.revision))
        return result, refs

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
                    answer_refs=json.loads(item["answer_refs_json"]),
                    question=item["question"],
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
            requested_mode=row["requested_mode"],
            effective_mode=row["effective_mode"],
            degraded_reason=row["degraded_reason"],
            selected_item_ids=json.loads(row["selected_items_json"]),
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
            missing = json.loads(item["needs_confirmation_json"])
            if not body:
                status = "failed"
            elif PLACEHOLDER_RE.search(body) or (missing and not patch.confirm):
                status = "needs_confirmation"
                if PLACEHOLDER_RE.search(body) and not missing:
                    missing = ["仍含待确认占位，请本人补充并确认"]
            else:
                status = "ready"
                missing = []
            db.execute(
                "UPDATE kit_items SET body = ?, status = ?, needs_confirmation_json = ?, "
                "revision = revision + 1 WHERE kit_id = ? AND id = ?",
                (
                    body,
                    status,
                    json.dumps(missing, ensure_ascii=False),
                    str(kit_id),
                    item_id,
                ),
            )
            db.execute(
                "UPDATE application_kits SET revision = revision + 1 WHERE id = ?",
                (str(kit_id),),
            )
        log_event(logger, "kit.item_checked", node="kits", status=status)
        return self.get(kit_id)

    def approve(self, kit_id: UUID, payload: KitApproval | None = None) -> ApplicationKit | None:
        with self.library.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            kit = db.execute(
                "SELECT * FROM application_kits WHERE id = ?", (str(kit_id),)
            ).fetchone()
            if kit is None:
                return None
            if kit["state"] == "approved":
                return self.get(kit_id)
            if payload and payload.expected_revision is not None:
                if kit["revision"] != payload.expected_revision:
                    raise KitConflict(kit["revision"])
            items = db.execute(
                "SELECT * FROM kit_items WHERE kit_id = ? ORDER BY sort, id", (str(kit_id),)
            ).fetchall()
            selected = payload.selected_item_ids if payload else None
            if selected is None:
                selected = [item["id"] for item in items]
            if not selected:
                raise KitError("至少选择一个可交付条目")
            by_id = {item["id"]: item for item in items}
            if any(identity not in by_id for identity in selected):
                raise KitError("入选清单包含不属于本材料包的条目")
            for identity in selected:
                item = by_id[identity]
                if item["status"] != "ready" or PLACEHOLDER_RE.search(item["body"]):
                    raise KitError("仍有待确认或不可交付的入选条目")
            db.execute(
                "UPDATE application_kits SET state = 'approved', selected_items_json = ?, "
                "revision = revision + 1 WHERE id = ?",
                (json.dumps(selected), str(kit_id)),
            )
        log_event(logger, "kit.approved", node="kits", status="success", item_count=len(selected))
        return self.get(kit_id)

    def fork(self, kit_id: UUID) -> ApplicationKit:
        source = self.get(kit_id)
        if source is None:
            raise KitError("材料包不存在")
        identity = str(uuid4())
        with self.library.connection() as db:
            db.execute(
                "INSERT INTO application_kits (id, run_id, job_index, job_id, variant_id, "
                "variant_revision, revision, state, created_at, requested_mode, effective_mode, "
                "degraded_reason, selected_items_json) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'draft', ?, 'local', 'local', NULL, '[]')",
                (
                    identity,
                    str(source.run_id),
                    source.job_index,
                    str(source.job_id),
                    str(source.variant_id) if source.variant_id else None,
                    source.variant_revision,
                    timestamp(),
                ),
            )
            for item in source.items:
                db.execute(
                    "INSERT INTO kit_items (id, kit_id, kind, body, fact_refs_json, status, "
                    "needs_confirmation_json, revision, sort, answer_refs_json, question) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
                    (
                        str(uuid4()),
                        identity,
                        item.kind,
                        item.body,
                        json.dumps([ref.model_dump(mode="json") for ref in item.fact_refs]),
                        item.status,
                        json.dumps(item.needs_confirmation, ensure_ascii=False),
                        source.items.index(item),
                        json.dumps([ref.model_dump(mode="json") for ref in item.answer_refs]),
                        item.question,
                    ),
                )
        return self.get(identity)

    # -------------------------------------------------------------- export

    def export(self, kit_id: UUID) -> tuple[bytes, str, str]:
        kit = self.get(kit_id)
        if kit is None:
            raise KitError("材料包不存在")
        if kit.state != "approved":
            raise KitError("只有已定稿的材料包才能导出")
        selected = set(kit.selected_item_ids)
        ready = [
            item
            for item in kit.items
            if item.status == "ready" and (not selected or item.item_id in selected)
        ]
        if not ready:
            raise KitError("没有可导出的正式条目")
        if any(PLACEHOLDER_RE.search(item.body) for item in ready):
            raise KitError("入选条目仍含待确认占位，不能导出")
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
