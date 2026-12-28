"""Job-tailored resume variant routes."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.core.logging import log_event
from app.schemas.resume_variant import (
    VariantApproval,
    VariantCreate,
    VariantDetail,
    VariantPatch,
    VariantSummary,
)
from app.services.library import LibraryStore
from app.services.resume_variants import ResumeVariantStore, VariantConflict, VariantError

router = APIRouter(prefix="/library", tags=["variants"])
logger = logging.getLogger("jobpilot")


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


def get_variants(request: Request) -> ResumeVariantStore:
    return ResumeVariantStore(request.app.state.library)


Store = Annotated[LibraryStore, Depends(get_library)]
Variants = Annotated[ResumeVariantStore, Depends(get_variants)]


def _handle(exc: VariantError) -> HTTPException:
    return HTTPException(422, str(exc))


@router.post("/runs/{run_id}/variants/{index}", response_model=VariantDetail, status_code=201)
def create_variant(
    run_id: UUID, index: int, payload: VariantCreate, store: Variants, request: Request
):
    try:
        result = store.create(run_id, index, payload)
    except VariantError as exc:
        raise _handle(exc) from None
    log_event(logger, "variant.created", request_id=request.state.request_id, status="success")
    return result


@router.get("/variants", response_model=list[VariantSummary])
def list_variants(store: Variants, job_id: UUID | None = None):
    return store.list(job_id)


@router.get("/variants/{identity}", response_model=VariantDetail)
def read_variant(identity: UUID, store: Variants):
    result = store.get(identity)
    if result is None:
        raise HTTPException(404, "版本不存在或已删除")
    return result


@router.patch("/variants/{identity}", response_model=VariantDetail)
def patch_variant(identity: UUID, payload: VariantPatch, store: Variants, request: Request):
    try:
        result = store.patch(identity, payload)
    except VariantConflict as exc:
        raise HTTPException(
            409, {"message": "该版本已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except VariantError as exc:
        raise _handle(exc) from None
    if result is None:
        raise HTTPException(404, "版本不存在或已删除")
    return result


@router.post("/variants/{identity}/approve", response_model=VariantDetail)
def approve_variant(
    identity: UUID, store: Variants, request: Request, payload: VariantApproval | None = None
):
    try:
        result = store.approve(identity, payload.expected_revision if payload else None)
    except VariantConflict as exc:
        raise HTTPException(
            409, {"message": "该版本已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except VariantError as exc:
        raise _handle(exc) from None
    if result is None:
        raise HTTPException(404, "版本不存在或已删除")
    log_event(logger, "variant.approved", request_id=request.state.request_id, status="success")
    return result


@router.post("/variants/{identity}/fork", response_model=VariantDetail, status_code=201)
def fork_variant(identity: UUID, store: Variants, request: Request):
    try:
        result = store.fork(identity)
    except VariantError as exc:
        raise _handle(exc) from None
    if result is None:
        raise HTTPException(404, "版本不存在或已删除")
    return result


@router.get("/variants/{identity}/export")
def export_variant(identity: UUID, store: Variants, fmt: str = "md"):
    try:
        content, media_type, filename = store.export(identity, fmt)
    except VariantError as exc:
        raise _handle(exc) from None
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/variants/{identity}", status_code=204)
def delete_variant(identity: UUID, store: Variants):
    if not store.delete(identity):
        raise HTTPException(404, "版本不存在或已删除")
    return None
