"""Complete workflow state shared by the Day 8 LangGraph nodes."""

from typing import Literal, TypedDict
from uuid import uuid4

from app.schemas.batch import BatchStatistics
from app.schemas.candidate import CandidateProfile
from app.schemas.gap import SkillGap
from app.schemas.input import FileAnalysisInput, InternalInput
from app.schemas.job import JobProfile
from app.schemas.learning import LearningPlan, RetrievedDocument
from app.schemas.match import MatchResult
from app.schemas.pros_cons import JobProsCons
from app.schemas.report import FinalReport, ResumeSuggestion
from app.utils.resume_files import ResumeDocument


class JobPilotState(TypedDict):
    resume_document: ResumeDocument | None
    resume_path: str | None
    resume_text: str | None
    raw_jobs: list[str]
    job_sources: list[str | None]
    candidate_profile: CandidateProfile | None
    job_profiles: list[JobProfile]
    pros_cons: list[JobProsCons]
    pros_cons_errors: dict[int, str]
    match_results: list[MatchResult]
    selected_job_index: int | None
    skill_gaps: list[SkillGap]
    job_gaps: dict[int, list[SkillGap]]
    retrieved_context: list[RetrievedDocument]
    learning_plan: LearningPlan | None
    resume_suggestions: list[ResumeSuggestion]
    batch_statistics: BatchStatistics | None
    final_report: FinalReport | None
    errors: list[str]
    retry_count: int
    request_id: str
    status: Literal["running", "success", "partial", "failed"]
    job_errors: dict[int, str]
    match_errors: dict[int, str]
    repair_target: str | None
    validation_issues: list[str]
    need_advice: bool
    learning_enabled: bool
    reuse_parsed: bool
    quick_compare: bool


def create_initial_state(
    *,
    raw_jobs: list[str],
    resume_text: str | None = None,
    resume_path: str | None = None,
    job_sources: list[str | None] | None = None,
    selected_job_index: int = 0,
    need_advice: bool = True,
    resume_document: ResumeDocument | None = None,
    request_id: str | None = None,
) -> JobPilotState:
    if resume_document is not None:
        resume_text = resume_document.text
    validated = InternalInput(
        resume_path=resume_path,
        resume_text=resume_text,
        raw_jobs=raw_jobs,
        job_sources=job_sources or [],
        selected_job_index=selected_job_index,
        need_advice=need_advice,
    )
    return _base_state(validated, resume_document, request_id)


def _base_state(validated: InternalInput | FileAnalysisInput, resume_document, request_id):
    # Normalise to one entry per JD so index alignment never depends on the caller.
    sources = list(validated.job_sources) or [None] * len(validated.raw_jobs)
    return JobPilotState(
        resume_document=resume_document,
        resume_path=getattr(validated, "resume_path", None),
        resume_text=getattr(validated, "resume_text", None),
        raw_jobs=list(validated.raw_jobs),
        job_sources=sources,
        candidate_profile=None,
        job_profiles=[],
        pros_cons=[],
        pros_cons_errors={},
        match_results=[],
        selected_job_index=validated.selected_job_index,
        skill_gaps=[],
        job_gaps={},
        retrieved_context=[],
        learning_plan=None,
        resume_suggestions=[],
        batch_statistics=None,
        final_report=None,
        errors=[],
        retry_count=0,
        request_id=request_id or str(uuid4()),
        status="running",
        job_errors={},
        match_errors={},
        repair_target=None,
        validation_issues=[],
        need_advice=validated.need_advice,
        learning_enabled=True,
        reuse_parsed=False,
        quick_compare=False,
    )


def create_detail_state(raw_jobs, sources, report: FinalReport, index: int, request_id: str):
    selection = FileAnalysisInput(
        raw_jobs=raw_jobs, job_sources=sources, selected_job_index=index, need_advice=True
    )
    state = _base_state(selection, None, request_id)
    state.update(
        candidate_profile=report.candidate_profile,
        job_profiles=report.job_profiles,
        match_results=report.match_results,
        batch_statistics=report.batch_statistics,
        job_errors=report.job_errors,
        match_errors=report.match_errors,
        pros_cons=report.pros_cons,
        reuse_parsed=True,
    )
    return state
