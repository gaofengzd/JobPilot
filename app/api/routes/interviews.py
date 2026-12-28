"""Interview session, company notes and practice routes (R13)."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.dependencies import get_services
from app.core.logging import log_event
from app.schemas.interview_session import (
    AnswerCreate,
    CompanyNote,
    CompanyNoteCreate,
    CompanyNotePatch,
    Debrief,
    InterviewSession,
    InterviewTurn,
    SessionCreate,
)
from app.services.interview_sessions import InterviewSessionStore, SessionError
from app.services.library import LibraryStore

router = APIRouter(prefix="/library", tags=["interviews"])
logger = logging.getLogger("jobpilot")


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


def get_sessions(request: Request) -> InterviewSessionStore:
    return InterviewSessionStore(
        request.app.state.library,
        llm_factory=lambda: get_services(request).llm,
    )


Store = Annotated[LibraryStore, Depends(get_library)]
Sessions = Annotated[InterviewSessionStore, Depends(get_sessions)]


def _missing():
    return HTTPException(404, "记录不存在或已删除")


@router.get("/jobs/{job_id}/company-notes", response_model=list[CompanyNote])
def list_company_notes(job_id: UUID, store: Sessions):
    return store.list_notes(job_id)


@router.post("/jobs/{job_id}/company-notes", response_model=CompanyNote, status_code=201)
def add_company_note(job_id: UUID, payload: CompanyNoteCreate, store: Sessions):
    try:
        return store.add_note(job_id, payload)
    except SessionError as exc:
        raise HTTPException(422, str(exc)) from None


@router.patch("/company-notes/{note_id}", response_model=CompanyNote)
def patch_company_note(note_id: UUID, payload: CompanyNotePatch, store: Sessions):
    try:
        result = store.patch_note(note_id, payload)
    except SessionError as exc:
        raise HTTPException(409, str(exc)) from None
    if result is None:
        raise _missing()
    return result


@router.delete("/company-notes/{note_id}", status_code=204)
def delete_company_note(note_id: UUID, store: Sessions):
    if not store.delete_note(note_id):
        raise _missing()
    return Response(status_code=204)


@router.post("/interview-sessions", response_model=InterviewSession, status_code=201)
def create_session(payload: SessionCreate, store: Sessions, request: Request):
    try:
        return store.create(payload)
    except (SessionError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception:
        log_event(
            logger,
            "interview.feedback_failed",
            request_id=request.state.request_id,
            status="failed",
        )
        raise


@router.get("/interview-sessions", response_model=list[InterviewSession])
def list_sessions(
    store: Sessions,
    job_id: UUID | None = None,
    attempt_id: UUID | None = None,
    run_id: UUID | None = None,
):
    return store.list(job_id=job_id, attempt_id=attempt_id, run_id=run_id)


@router.get("/interview-sessions/{session_id}", response_model=InterviewSession)
def read_session(session_id: UUID, store: Sessions):
    result = store.get(session_id)
    if result is None:
        raise _missing()
    return result


@router.delete("/interview-sessions/{session_id}", status_code=204)
def delete_session(session_id: UUID, store: Sessions):
    if not store.delete(session_id):
        raise _missing()
    return Response(status_code=204)


@router.post(
    "/interview-sessions/{session_id}/answers", response_model=InterviewTurn, status_code=201
)
def add_answer(session_id: UUID, payload: AnswerCreate, store: Sessions):
    try:
        return store.add_answer(session_id, payload)
    except SessionError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/interview-sessions/{session_id}/debrief", response_model=InterviewSession)
def debrief_session(session_id: UUID, payload: Debrief, store: Sessions):
    result = store.debrief(session_id, payload)
    if result is None:
        raise _missing()
    return result


@router.get("/interview-sessions/{session_id}/export.md", response_class=Response)
def export_session(session_id: UUID, store: Sessions):
    session = store.get(session_id)
    if session is None:
        raise _missing()
    content = _render_markdown(session)
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="interview-{session_id}.md"'},
    )


def _render_markdown(session: InterviewSession) -> str:
    lines = [f"# 面试复盘 · {session.plan.job_title}", "", f"来源：{session.plan.source_label}", ""]
    for question in session.plan.questions:
        lines.append(f"## {question.prompt}")
        for step in question.star:
            lines.append(
                f"- **{step.label}**：{step.prompt}"
                + ("（请本人补充）" if step.needs_input else "")
            )
        lines.append("")
    lines.append("## 我的回答")
    for turn in session.turns:
        question = next(
            (q for q in session.plan.questions if q.question_id == turn.question_id), None
        )
        lines.append(f"- 题目：{question.prompt if question else turn.question_id}")
        lines.append(f"  - 回答：{turn.answer}")
        if turn.feedback.unverified:
            lines.append(f"  - 待核实：{'；'.join(turn.feedback.unverified)}")
    if session.debrief:
        lines.append("")
        lines.append("## 复盘")
        lines.append(session.debrief.reflection)
        lines.append("")
        lines.append("## 后续待办")
        lines.extend(f"- {item}" for item in session.debrief.todos)
    return "\n".join(lines) + "\n"
