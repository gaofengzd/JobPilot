"""Batch job analysis endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.contracts import JobAnalyzeRequest, JobBatchRequest, JobBatchResponse
from app.api.dependencies import ApiServices, get_services
from app.core.exceptions import JobPilotError
from app.schemas.job import JobProfile

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/analyze", response_model=JobProfile)
def analyze_job(
    payload: JobAnalyzeRequest,
    request: Request,
    services: ApiServices = Depends(get_services),
) -> JobProfile:
    return services.jd_analyzer.analyze(
        payload.jd_text,
        job_index=payload.job_index,
        source_id=f"job:{payload.job_index}",
        request_id=request.state.request_id,
    )


@router.post("/batch", response_model=JobBatchResponse)
def analyze_batch(
    payload: JobBatchRequest,
    request: Request,
    services: ApiServices = Depends(get_services),
) -> JobBatchResponse:
    if len(payload.raw_jobs) > services.settings.max_jobs:
        raise HTTPException(
            status_code=422,
            detail=f"Request carries {len(payload.raw_jobs)} JD(s) but max_jobs="
            f"{services.settings.max_jobs}; raise MAX_JOBS to submit more per request.",
        )
    request_id = request.state.request_id
    jobs = []
    errors: dict[int, str] = {}
    sources = payload.job_sources
    for index, text in enumerate(payload.raw_jobs):
        try:
            profile = services.jd_analyzer.analyze(
                text,
                job_index=index,
                source_id=f"job:{index}",
                request_id=request_id,
            )
        except JobPilotError as exc:
            errors[index] = str(exc)
            continue
        jobs.append(profile.model_copy(update={"source_url": sources[index] if sources else None}))
    matches = [services.matching_engine.match(payload.candidate_profile, job) for job in jobs]
    statistics = services.batch_analyzer.analyze(
        payload.candidate_profile,
        jobs,
        total_jobs=len(payload.raw_jobs),
    )
    return JobBatchResponse(
        job_profiles=jobs,
        match_results=matches,
        batch_statistics=statistics,
        job_errors=errors,
    )
