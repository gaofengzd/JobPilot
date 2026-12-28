"""Transport-only health endpoint; it does not initialize model services."""

import os

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "jobpilot-api", "version": "1.1.0"}


@router.get("/health/capabilities")
def capabilities() -> dict[str, int]:
    try:
        max_jobs = int(os.getenv("MAX_JOBS", "20"))
    except ValueError:
        max_jobs = 20
    return {"max_jobs": max(1, min(50, max_jobs))}
