"""Shared workbench analysis, independent of HTTP and SQLite."""

import logging

from app.business.education import compare_education
from app.business.workbench import compare_conditions
from app.core.logging import log_event
from app.graph.state import create_initial_state
from app.schemas.library import JobDraft, LibraryJob, PreviewRun
from app.schemas.workbench import Preferences
from app.utils.resume_files import ResumeDocument

logger = logging.getLogger("jobpilot")


def compare_jobs(
    jobs: list[JobDraft] | list[LibraryJob],
    document: ResumeDocument,
    preferences: Preferences,
    request_id: str,
    execute,
    *,
    need_advice: bool,
    quick_compare: bool = True,
) -> PreviewRun:
    # Card labels are display metadata. Matching and condition checks share the stored JD.
    jd_texts = [job.text for job in jobs]
    state = create_initial_state(
        raw_jobs=jd_texts,
        job_sources=[job.source for job in jobs],
        resume_document=document,
        request_id=request_id,
        need_advice=need_advice,
    )
    state["learning_enabled"] = False
    state["quick_compare"] = quick_compare and not need_advice
    report = execute(state)
    requirements = {
        profile.job_index: profile.education_requirement for profile in report.job_profiles
    }
    conditions = {
        index: compare_conditions(jd_text, preferences, index)
        for index, jd_text in enumerate(jd_texts)
    }
    for index, jd_text in enumerate(jd_texts):
        education = compare_education(
            requirements.get(index), jd_text, report.candidate_profile, document, index
        )
        if education is not None:
            conditions[index].append(education)
            log_event(
                logger,
                "library.education.checked",
                node="library",
                job_index=index,
                status=education.status,
            )
    if any(conditions.values()):
        log_event(
            logger,
            "library.conditions.checked",
            request_id=request_id,
            node="library",
            status="success",
        )
    return PreviewRun(report=report, conditions=conditions)
