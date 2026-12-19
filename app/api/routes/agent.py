"""Complete JobPilot workflow endpoint."""

import logging
from time import perf_counter

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import ApiServices, get_services
from app.core.logging import log_event
from app.graph.state import create_initial_state
from app.schemas.input import AgentInput, FileAnalysisInput
from app.schemas.report import FinalReport
from app.utils.resume_files import MAX_RESUME_BYTES, load_resume_bytes

logger = logging.getLogger("jobpilot")

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/run", response_model=FinalReport)
def run_agent(
    payload: AgentInput,
    request: Request,
    services: ApiServices = Depends(get_services),
) -> FinalReport:
    if len(payload.raw_jobs) > services.settings.max_jobs:
        raise HTTPException(422, "Too many jobs for configured MAX_JOBS")
    state = create_initial_state(
        resume_text=payload.resume_text,
        raw_jobs=payload.raw_jobs,
        job_sources=payload.job_sources,
        selected_job_index=payload.selected_job_index,
        need_advice=payload.need_advice,
        request_id=request.state.request_id,
    )
    return execute_workflow(state, services)


def execute_workflow(state, services: ApiServices) -> FinalReport:
    started = perf_counter()
    log_event(
        logger,
        "workflow.started",
        request_id=state["request_id"],
        node="agent.run",
        status="running",
    )
    try:
        result = services.workflow.invoke(state)
    except Exception as exc:
        log_event(
            logger,
            "workflow.failed",
            level=logging.ERROR,
            request_id=state["request_id"],
            node="workflow",
            status="failed",
            duration_ms=round((perf_counter() - started) * 1000, 2),
            error_type=type(exc).__name__,
        )
        raise
    report = result["final_report"]
    log_event(
        logger,
        "workflow.completed",
        request_id=state["request_id"],
        node="workflow",
        status=report.status,
        duration_ms=round((perf_counter() - started) * 1000, 2),
    )
    return report


@router.post("/run-file", response_model=FinalReport)
async def run_agent_file(
    request: Request,
    file: UploadFile = File(...),
    payload: str = Form(...),
    services: ApiServices = Depends(get_services),
) -> FinalReport:
    """Keep page/line provenance intact; uploaded files never become server paths."""
    try:
        options = FileAnalysisInput.model_validate_json(payload)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_context=False)) from None
    if len(options.raw_jobs) > services.settings.max_jobs:
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "raw_jobs"],
                    "msg": "Too many jobs for configured MAX_JOBS",
                    "type": "value_error",
                }
            ]
        )
    data = await file.read(MAX_RESUME_BYTES + 1)
    document = await run_in_threadpool(load_resume_bytes, file.filename or "", data)
    log_event(
        logger,
        "resume.file.loaded",
        request_id=request.state.request_id,
        node="agent.run-file",
        status="success",
        input_chars=len(document.text),
    )
    state = create_initial_state(
        resume_document=document,
        request_id=request.state.request_id,
        **options.model_dump(),
    )
    return await run_in_threadpool(execute_workflow, state, services)
