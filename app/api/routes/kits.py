"""Application kit routes: priorities, ATS review and material assembly (R11)."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.dependencies import get_services
from app.business.ats_review import build_review
from app.business.priority import compute_priorities
from app.core.logging import log_event
from app.schemas.application_kit import (
    ApplicationKit,
    AtsReview,
    JobPriority,
    KitApproval,
    KitCreate,
    KitItemPatch,
    OperationStatus,
)
from app.services.application_kits import (
    ApplicationKitStore,
    KitConflict,
    KitError,
    KitOperationConflict,
)
from app.services.library import LibraryStore
from app.services.operations import OperationStore
from app.services.resume_variants import ResumeVariantStore, build_document, visible_document

router = APIRouter(prefix="/library", tags=["kits"])
logger = logging.getLogger("jobpilot")


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


def get_kits(request: Request) -> ApplicationKitStore:
    return ApplicationKitStore(
        request.app.state.library,
        llm_factory=lambda: get_services(request).llm,
    )


Store = Annotated[LibraryStore, Depends(get_library)]
Kits = Annotated[ApplicationKitStore, Depends(get_kits)]


def _missing():
    return HTTPException(404, "记录不存在或已删除")


@router.get("/runs/{identity}/priorities", response_model=list[JobPriority])
def priorities(identity: UUID, store: Store):
    run = store.run(identity)
    if run is None:
        raise _missing()
    result = compute_priorities(run, store.applications())
    log_event(logger, "priority.computed", node="kits", status="success", item_count=len(result))
    return result


@router.get("/variants/{identity}/ats-review", response_model=AtsReview)
def ats_review(identity: UUID, store: Store):
    variants = ResumeVariantStore(store)
    detail = variants.get(identity)
    if detail is None:
        raise _missing()
    if detail.state not in ("approved", "draft"):
        raise HTTPException(422, "该版本状态不支持 ATS 自检")
    run = store.run(detail.run_id)
    if run is None:
        raise _missing()
    job_profile = next(
        (item for item in run.report.job_profiles if item.job_index == detail.job_index), None
    )
    title = (job_profile.title if job_profile else None) or run.jobs[detail.job_index].title or ""
    original = build_document(run.report.candidate_profile, job_profile, "general")
    result = build_review(
        variant_id=detail.id,
        variant_revision=detail.revision,
        job_id=detail.job_id,
        job_title=title,
        original=original,
        selected=visible_document(detail.document),
        job=job_profile,
        contact_present=None,
    )
    log_event(logger, "ats.reviewed", node="kits", status="success")
    return result


@router.post("/runs/{run_id}/kits/{index}", response_model=ApplicationKit, status_code=201)
def create_kit(run_id: UUID, index: int, payload: KitCreate, store: Kits, request: Request):
    try:
        result = store.create(run_id, index, payload, request_id=request.state.request_id)
    except KitOperationConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except KitError as exc:
        raise HTTPException(422, str(exc)) from None
    log_event(logger, "kit.generated", request_id=request.state.request_id, status="success")
    return result


@router.get("/operations/{operation_id}", response_model=OperationStatus)
def operation_status(operation_id: str, request: Request, operation_type: str | None = None):
    result = OperationStore(request.app.state.library).get(operation_id, operation_type)
    if result is None:
        raise _missing()
    return result


@router.get("/kits", response_model=list[ApplicationKit])
def list_kits(store: Kits, run_id: UUID | None = None, job_id: UUID | None = None):
    return store.list(run_id, job_id)


@router.get("/kits/{identity}", response_model=ApplicationKit)
def read_kit(identity: UUID, store: Kits):
    result = store.get(identity)
    if result is None:
        raise _missing()
    return result


@router.patch("/kits/{identity}/items/{item_id}", response_model=ApplicationKit)
def patch_kit_item(identity: UUID, item_id: str, payload: KitItemPatch, store: Kits):
    try:
        result = store.patch_item(identity, item_id, payload)
    except KitConflict as exc:
        raise HTTPException(
            409, {"message": "该条目已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except KitError as exc:
        raise HTTPException(422, str(exc)) from None
    if result is None:
        raise _missing()
    return result


@router.post("/kits/{identity}/approve", response_model=ApplicationKit)
def approve_kit(identity: UUID, store: Kits, request: Request, payload: KitApproval | None = None):
    try:
        result = store.approve(identity, payload)
    except KitConflict as exc:
        raise HTTPException(
            409, {"message": "材料包已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except KitError as exc:
        raise HTTPException(422, str(exc)) from None
    if result is None:
        raise _missing()
    return result


@router.post("/kits/{identity}/fork", response_model=ApplicationKit, status_code=201)
def fork_kit(identity: UUID, store: Kits):
    try:
        return store.fork(identity)
    except KitError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/kits/{identity}/export")
def export_kit(identity: UUID, store: Kits):
    try:
        content, media_type, filename = store.export(identity)
    except KitError as exc:
        raise HTTPException(422, str(exc)) from None
    log_event(logger, "kit.exported", node="kits", status="success")
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
