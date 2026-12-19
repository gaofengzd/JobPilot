"""Thin LangGraph nodes that orchestrate existing business modules."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import RLock
from typing import Protocol

from app.agents.gap_analyzer import GapAnalyzer
from app.agents.learning_planner import LearningPlanner
from app.agents.reflection import Reflection, repair_target
from app.agents.resume_optimizer import ResumeOptimizer
from app.business.batch_analyzer import BatchAnalyzer
from app.core.exceptions import JobPilotError, MatchCalculationError
from app.core.logging import log_event
from app.graph.state import JobPilotState
from app.schemas.candidate import CandidateProfile
from app.schemas.gap import SkillGap
from app.schemas.input import InternalInput
from app.schemas.job import JobProfile
from app.schemas.learning import RetrievedDocument
from app.schemas.match import MatchResult
from app.schemas.pros_cons import JobProsCons
from app.schemas.report import FinalReport
from app.tools.retrieval_tool import DirectKnowledgeTool, KnowledgeToolLike, RetrieveKnowledgeTool
from app.utils.resume_files import ResumeDocument, load_resume

logger = logging.getLogger("jobpilot")


class ResumeParserLike(Protocol):
    def parse_text(self, text: str, *, source_id: str, request_id: str) -> CandidateProfile: ...

    def parse_document(self, document: ResumeDocument, *, request_id: str) -> CandidateProfile: ...


class JDAnalyzerLike(Protocol):
    def analyze(
        self,
        text: str,
        *,
        job_index: int,
        source_id: str,
        request_id: str,
    ) -> JobProfile: ...


class ProsConsLike(Protocol):
    def analyze(
        self,
        text: str,
        *,
        job_index: int,
        source_id: str | None = None,
        request_id: str | None = None,
    ) -> JobProsCons: ...


class MatchingEngineLike(Protocol):
    def match(self, candidate: CandidateProfile, job: JobProfile) -> MatchResult: ...


class GapRetrieverLike(Protocol):
    def retrieve(self, gap: SkillGap) -> list[RetrievedDocument]: ...


@dataclass
class WorkflowDependencies:
    resume_parser: ResumeParserLike
    jd_analyzer: JDAnalyzerLike
    matching_engine: MatchingEngineLike
    gap_analyzer: GapAnalyzer
    batch_analyzer: BatchAnalyzer
    learning_planner: LearningPlanner
    resume_optimizer: ResumeOptimizer
    pros_cons_extractor: ProsConsLike | None = None
    retriever: GapRetrieverLike | None = None
    retriever_factory: Callable[[], GapRetrieverLike] | None = None
    knowledge_tool: KnowledgeToolLike | None = None
    knowledge_tool_factory: Callable[[], KnowledgeToolLike] | None = None
    reflection: Reflection | None = None
    max_repair_attempts: int = 2
    _initialization_lock: object = field(default_factory=RLock, repr=False)

    def get_retriever(self) -> GapRetrieverLike:
        with self._initialization_lock:
            return self._get_retriever()

    def _get_retriever(self) -> GapRetrieverLike:
        if self.retriever is None:
            if self.retriever_factory is None:
                raise RuntimeError("Learning retrieval is not configured.")
            self.retriever = self.retriever_factory()
        return self.retriever

    def get_knowledge_tool(self) -> KnowledgeToolLike:
        with self._initialization_lock:
            return self._get_knowledge_tool()

    def _get_knowledge_tool(self) -> KnowledgeToolLike:
        if self.knowledge_tool is None:
            if self.knowledge_tool_factory is not None:
                self.knowledge_tool = self.knowledge_tool_factory()
            else:
                self.knowledge_tool = DirectKnowledgeTool(
                    RetrieveKnowledgeTool(self.get_retriever())
                )
        return self.knowledge_tool

    def get_reflection(self) -> Reflection:
        with self._initialization_lock:
            return self._get_reflection()

    def _get_reflection(self) -> Reflection:
        if self.reflection is None:
            self.reflection = Reflection()
        return self.reflection


class WorkflowNodes:
    def __init__(self, dependencies: WorkflowDependencies) -> None:
        self.dependencies = dependencies

    def validate_input(self, state: JobPilotState) -> dict[str, object]:
        InternalInput(
            resume_path=state["resume_path"],
            resume_text=state["resume_text"],
            raw_jobs=state["raw_jobs"],
            job_sources=state["job_sources"],
            selected_job_index=state["selected_job_index"] or 0,
            need_advice=state["need_advice"],
        )
        return {}

    def parse_resume(self, state: JobPilotState) -> dict[str, object]:
        if state.get("resume_document") is not None:
            profile = self.dependencies.resume_parser.parse_document(
                state["resume_document"], request_id=state["request_id"]
            )
        elif state["resume_text"] is not None:
            profile = self.dependencies.resume_parser.parse_text(
                state["resume_text"],
                source_id="resume:text",
                request_id=state["request_id"],
            )
        else:
            document = load_resume(state["resume_path"] or "")
            profile = self.dependencies.resume_parser.parse_document(
                document,
                request_id=state["request_id"],
            )
        return {"candidate_profile": profile}

    def analyze_jobs(self, state: JobPilotState) -> dict[str, object]:
        profiles: list[JobProfile] = []
        errors: dict[int, str] = {}
        sources = state["job_sources"]
        for index, text in enumerate(state["raw_jobs"]):
            try:
                profile = self.dependencies.jd_analyzer.analyze(
                    text,
                    job_index=index,
                    source_id=f"job:{index}",
                    request_id=state["request_id"],
                )
            except JobPilotError as exc:
                errors[index] = str(exc)
                log_event(
                    logger,
                    "workflow.jd.failed",
                    level=logging.WARNING,
                    request_id=state["request_id"],
                    node="analyze_jobs",
                    status="failed",
                    job_index=index,
                    error_type=type(exc).__name__,
                )
                continue
            # The posting link is user provenance: it is attached here instead of
            # being asked of the extractor, so it can never be hallucinated. The
            # guard keeps a hand-built state from turning a short list into an
            # IndexError that aborts the whole batch.
            source = sources[index] if index < len(sources) else None
            profiles.append(profile.model_copy(update={"source_url": source}))
        return {"job_profiles": profiles, "job_errors": errors}

    def analyze_pros_cons(self, state: JobPilotState) -> dict[str, object]:
        """Collect JD-only pros and cons; a failure degrades instead of aborting.

        Pros and cons are an enhancement for the decision list, so this node
        never fails the run: a posting whose extraction fails simply has no
        points, and the reason is kept aside for the report warnings.
        """
        extractor = self.dependencies.pros_cons_extractor
        if extractor is None:
            return {}
        results: list[JobProsCons] = []
        errors: dict[int, str] = {}
        for index, text in enumerate(state["raw_jobs"]):
            # A posting that could not be parsed has no profile to enrich.
            if index in state["job_errors"]:
                continue
            try:
                results.append(
                    extractor.analyze(
                        text,
                        job_index=index,
                        source_id=f"job:{index}",
                        request_id=state["request_id"],
                    )
                )
            except JobPilotError as exc:
                errors[index] = str(exc)
        return {"pros_cons": results, "pros_cons_errors": errors}

    def calculate_matches(self, state: JobPilotState) -> dict[str, object]:
        candidate = _require_candidate(state)
        matches = []
        errors = dict(state.get("match_errors", {}))
        for job in state["job_profiles"]:
            if job.job_index in errors:
                continue
            try:
                matches.append(self.dependencies.matching_engine.match(candidate, job))
            except MatchCalculationError as exc:
                errors[job.job_index] = str(exc)
                log_event(
                    logger,
                    "workflow.match.failed",
                    level=logging.WARNING,
                    request_id=state["request_id"],
                    node="calculate_matches",
                    status="failed",
                    job_index=job.job_index,
                    error_type=type(exc).__name__,
                )
        return {"match_results": matches, "match_errors": errors}

    def calculate_statistics(self, state: JobPilotState) -> dict[str, object]:
        candidate = _require_candidate(state)
        statistics = self.dependencies.batch_analyzer.analyze(
            candidate,
            state["job_profiles"],
            total_jobs=len(state["raw_jobs"]),
        )
        return {"batch_statistics": statistics}

    def analyze_gap(self, state: JobPilotState) -> dict[str, object]:
        selected = state["selected_job_index"]
        jobs = {job.job_index: job for job in state["job_profiles"]}
        matches = {match.job_index: match for match in state["match_results"]}
        # Every parsed job gets its own gap list so the list/detail UI can show
        # "what this posting needs" without re-running the workflow. Gap analysis
        # is deterministic Python, so covering all jobs costs no model calls.
        job_gaps: dict[int, list[SkillGap]] = {
            index: self.dependencies.gap_analyzer.analyze(job, matches[index])
            for index, job in jobs.items()
            if index in matches
        }
        updates: dict[str, object] = {"job_gaps": job_gaps}
        if selected not in jobs or selected not in matches:
            updates["skill_gaps"] = []
            updates["errors"] = [
                *state["errors"],
                f"Selected job index {selected} could not be analyzed.",
            ]
            return updates
        updates["skill_gaps"] = job_gaps.get(selected, [])
        return updates

    def retrieve_knowledge(self, state: JobPilotState) -> dict[str, object]:
        selected = state["selected_job_index"]
        if selected is None:
            return {"retrieved_context": []}
        errors = list(state["errors"])
        try:
            tool = self.dependencies.get_knowledge_tool()
        except (JobPilotError, OSError, ImportError, RuntimeError) as exc:
            log_event(
                logger,
                "workflow.knowledge.initialization_failed",
                level=logging.WARNING,
                request_id=state["request_id"],
                node="retrieve_knowledge",
                status="failed",
                job_index=selected,
                error_type=type(exc).__name__,
            )
            errors.append("知识库暂不可用，已保留基础匹配与能力差距。")
            return {"retrieved_context": [], "errors": errors}
        documents: dict[str, RetrievedDocument] = {}
        for gap in state["skill_gaps"]:
            try:
                results = tool.retrieve(
                    gap,
                    job_index=selected,
                    request_id=state["request_id"],
                )
            except JobPilotError as exc:
                errors.append(f"retrieve_knowledge_tool:{gap.skill}: {exc}")
                continue
            for document in results:
                documents.setdefault(document.chunk_id, document)
        return {"retrieved_context": list(documents.values()), "errors": errors}

    def create_learning_plan(self, state: JobPilotState) -> dict[str, object]:
        selected = state["selected_job_index"]
        if selected is None:
            return {"learning_plan": None}
        return {
            "learning_plan": self.dependencies.learning_planner.plan(
                job_index=selected,
                gaps=state["skill_gaps"],
                documents=state["retrieved_context"],
            )
        }

    def optimize_resume(self, state: JobPilotState) -> dict[str, object]:
        if not state["need_advice"]:
            return {"resume_suggestions": []}
        selected = state["selected_job_index"]
        jobs = {job.job_index: job for job in state["job_profiles"]}
        if selected not in jobs or selected in state.get("match_errors", {}):
            return {"resume_suggestions": []}
        return {
            "resume_suggestions": self.dependencies.resume_optimizer.optimize(
                _require_candidate(state),
                jobs[selected],
                state["skill_gaps"],
                request_id=state["request_id"],
            )
        }

    def reflect(self, state: JobPilotState) -> dict[str, object]:
        issues = self.dependencies.get_reflection().validate(state)
        return {
            "validation_issues": issues,
            "repair_target": repair_target(issues),
        }

    def repair_outputs(self, state: JobPilotState) -> dict[str, object]:
        target = state["repair_target"]
        updates: dict[str, object] = {"retry_count": state["retry_count"] + 1}
        selected = state["selected_job_index"]
        jobs = {job.job_index: job for job in state["job_profiles"]}
        if target == "match_results":
            updates.update(self.calculate_matches(state))
        if target in {"match_results", "skill_gaps"} and selected in jobs:
            matches = {
                item.job_index: item
                for item in updates.get("match_results", state["match_results"])
            }
            job_gaps = {
                index: self.dependencies.gap_analyzer.analyze(job, matches[index])
                for index, job in jobs.items()
                if index in matches
            }
            updates["job_gaps"] = job_gaps
            updates["skill_gaps"] = job_gaps.get(selected, [])
        effective_gaps = updates.get("skill_gaps", state["skill_gaps"])
        has_match = any(
            match.job_index == selected
            for match in updates.get("match_results", state["match_results"])
        )
        if (
            target in {"match_results", "skill_gaps", "learning_plan"}
            and has_match
            and state["need_advice"]
            and state["learning_enabled"]
        ):
            updates["learning_plan"] = self.dependencies.learning_planner.plan(
                job_index=selected,
                gaps=effective_gaps,
                documents=state["retrieved_context"],
            )
        if (
            target
            in {
                "match_results",
                "skill_gaps",
                "resume_suggestions",
            }
            and has_match
            and state["need_advice"]
        ):
            updates["resume_suggestions"] = self.dependencies.resume_optimizer.optimize(
                _require_candidate(state),
                jobs[selected],
                effective_gaps,
                request_id=state["request_id"],
            )
        log_event(
            logger,
            "workflow.repair.completed",
            request_id=state["request_id"],
            node="repair_outputs",
            attempt=updates["retry_count"],
            status="success",
        )
        return updates

    def finalize_reflection_failure(self, state: JobPilotState) -> dict[str, object]:
        target = state["repair_target"]
        updates: dict[str, object] = {
            "errors": [
                *state["errors"],
                "Reflection remained invalid after "
                f"{state['retry_count']} repairs: " + "; ".join(state["validation_issues"]),
            ]
        }
        if target == "match_results":
            updates.update(
                match_results=[],
                skill_gaps=[],
                job_gaps={},
                pros_cons=[],
                retrieved_context=[],
                learning_plan=None,
                resume_suggestions=[],
            )
        elif target == "skill_gaps":
            updates.update(
                skill_gaps=[],
                job_gaps={},
                retrieved_context=[],
                learning_plan=None,
                resume_suggestions=[],
            )
        elif target == "learning_plan":
            updates["learning_plan"] = None
        elif target == "resume_suggestions":
            updates["resume_suggestions"] = []
        return updates

    def build_final_report(self, state: JobPilotState) -> dict[str, object]:
        candidate = state["candidate_profile"]
        selected = state["selected_job_index"]
        valid_indexes = {match.job_index for match in state["match_results"]}
        errors = list(state["errors"])
        if candidate is None or not state["job_profiles"] or not state["match_results"]:
            status = "failed"
        elif (
            state["job_errors"]
            or state.get("match_errors")
            or errors
            or selected not in valid_indexes
        ):
            status = "partial"
        else:
            status = "success"
        warnings = list(state["learning_plan"].warnings) if state["learning_plan"] else []
        # A posting without pros/cons is reported, never silently dropped, but it
        # does not change the run status: the core analysis stayed complete.
        warnings.extend(
            f"岗位 {index} 的优缺点提取失败，已省略：{message}"
            for index, message in sorted(state["pros_cons_errors"].items())
        )
        report = FinalReport(
            request_id=state["request_id"],
            status=status,
            candidate_profile=candidate,
            job_profiles=state["job_profiles"],
            pros_cons=state["pros_cons"],
            match_results=state["match_results"],
            selected_job_index=selected,
            skill_gaps=state["skill_gaps"],
            job_gaps=state["job_gaps"],
            retrieved_context=state["retrieved_context"],
            learning_plan=state["learning_plan"],
            resume_suggestions=state["resume_suggestions"],
            batch_statistics=state["batch_statistics"],
            job_errors=state["job_errors"],
            match_errors=state.get("match_errors", {}),
            errors=errors,
            warnings=warnings,
        )
        return {"final_report": report, "status": status}


def _require_candidate(state: JobPilotState) -> CandidateProfile:
    candidate = state["candidate_profile"]
    if candidate is None:
        raise RuntimeError("Candidate profile is unavailable.")
    return candidate
