"""Personal dossier routes: preferences, facts and answer memory."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.logging import log_event
from app.schemas.dossier import (
    AnswerDraft,
    AnswerEntry,
    AnswerResolution,
    AnswerResolveRequest,
    AnswerUpdate,
    Fact,
    FactCandidate,
    FactDraft,
    FactUpdate,
    ProfileUpdate,
    UserProfile,
)
from app.services.dossier import DossierStore, RevisionConflict, SourceUnavailable, fact_candidates
from app.services.library import LibraryStore

router = APIRouter(prefix="/library", tags=["dossier"])
logger = logging.getLogger("jobpilot")


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


def get_dossier(request: Request) -> DossierStore:
    return DossierStore(request.app.state.library)


Store = Annotated[LibraryStore, Depends(get_library)]
Dossier = Annotated[DossierStore, Depends(get_dossier)]


def missing():
    return HTTPException(404, "记录不存在或已删除")


@router.get("/profile", response_model=UserProfile)
def read_profile(store: Dossier):
    return store.profile()


@router.put("/profile", response_model=UserProfile)
def save_profile(payload: ProfileUpdate, store: Dossier, request: Request):
    try:
        return store.save_profile(payload)
    except RevisionConflict as exc:
        raise HTTPException(
            409, {"message": "档案已被其他操作更新，请刷新后重试。", "revision": exc.current}
        ) from None


@router.get("/runs/{identity}/fact-candidates", response_model=list[FactCandidate])
def run_fact_candidates(identity: UUID, store: Store, dossier: Dossier):
    run = store.run(identity)
    if run is None:
        raise missing()
    return fact_candidates(run)


@router.get("/facts", response_model=list[Fact])
def list_facts(store: Dossier):
    return store.facts()


@router.post("/facts", response_model=Fact, status_code=201)
def create_fact(draft: FactDraft, store: Dossier, request: Request):
    try:
        return store.add_fact(draft)
    except SourceUnavailable as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/facts/{identity}", response_model=Fact)
def read_fact(identity: UUID, store: Dossier):
    result = store.fact(identity)
    if result is None:
        raise missing()
    return result


@router.patch("/facts/{identity}", response_model=Fact)
def update_fact(identity: UUID, payload: FactUpdate, store: Dossier, request: Request):
    try:
        result = store.update_fact(identity, payload)
    except RevisionConflict as exc:
        raise HTTPException(
            409, {"message": "该事实已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except SourceUnavailable as exc:
        raise HTTPException(422, str(exc)) from None
    if result is None:
        raise missing()
    return result


@router.post("/facts/{identity}/confirm", response_model=Fact)
def confirm_fact(identity: UUID, store: Dossier, request: Request):
    try:
        result = store.confirm_fact(identity)
    except SourceUnavailable as exc:
        raise HTTPException(422, str(exc)) from None
    if result is None:
        raise missing()
    log_event(logger, "fact.confirmed", request_id=request.state.request_id, status="success")
    return result


@router.post("/facts/{identity}/revoke", response_model=Fact)
def revoke_fact(identity: UUID, store: Dossier, request: Request):
    try:
        result = store.revoke_fact(identity)
    except SourceUnavailable as exc:
        raise HTTPException(422, str(exc)) from None
    if result is None:
        raise missing()
    return result


@router.delete("/facts/{identity}", status_code=204)
def delete_fact(identity: UUID, store: Dossier):
    if not store.delete_fact(identity):
        raise missing()
    return None


@router.get("/answers", response_model=list[AnswerEntry])
def list_answers(store: Dossier):
    return store.answers()


@router.post("/answers", response_model=AnswerEntry, status_code=201)
def create_answer(draft: AnswerDraft, store: Dossier, request: Request):
    log_event(logger, "answer.saved", request_id=request.state.request_id, status="success")
    return store.add_answer(draft)


@router.patch("/answers/{identity}", response_model=AnswerEntry)
def update_answer(identity: UUID, payload: AnswerUpdate, store: Dossier, request: Request):
    result = store.update_answer(identity, payload)
    if result is None:
        raise missing()
    return result


@router.delete("/answers/{identity}", status_code=204)
def delete_answer(identity: UUID, store: Dossier):
    if not store.delete_answer(identity):
        raise missing()
    return None


@router.post("/answers/resolve", response_model=AnswerResolution)
def resolve_answer(payload: AnswerResolveRequest, store: Dossier, request: Request):
    return store.resolve_answer(payload)
