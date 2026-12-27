"""Thin LangGraph nodes that orchestrate existing business modules."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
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
from app.core.progress import progress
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
    job_workers: int = 1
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

    def _extract(self, state, analyzer, stage, skipped):
        indices = [i for i in range(len(state["raw_jobs"])) if i not in skipped]

        def run(index):
            try:
                item = analyzer.analyze(
                    state["raw_jobs"][index],
                    job_index=index,
                    source_id=f"job:{index}",
                    request_id=state["request_id"],
                )
                progress(stage, index=index, status="success")
                return index, item, None
            except JobPilotError as exc:
                log_event(
                    logger,
                    "workflow.jd.failed"
                    if stage == "analyze_jobs"
                    else "workflow.pros_cons.failed",
                    level=logging.WARNING,
                    request_id=state["request_id"],
                    node=stage,
                    status="failed",
                    job_index=index,
                    error_type=type(exc).__name__,
                )
                progress(stage, index=index, status="failed")
                return index, None, str(exc)

        workers = min(len(indices), self.dependencies.job_workers)
        if workers <= 1:
            outcomes = [run(i) for i in indices]
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                tasks = [pool.submit(copy_context().run, run, i) for i in indices]
                outcomes = [task.result() for task in tasks]
        return (
            [item for _, item, _ in outcomes if item is not None],
            {i: error for i, _, error in outcomes if error is not None},
        )

    def analyze_jobs(self, state: JobPilotState) -> dict[str, object]:
        profiles, errors = self._extract(
            state, self.dependencies.jd_analyzer, "analyze_jobs", set()
        )
        sources = state["job_sources"]
        jobs = [
            p.model_copy(
                update={"source_url": sources[p.job_index] if p.job_index < len(sources) else None}
            )
            for p in profiles
        ]
        return {"job_profiles": jobs, "job_errors": errors}

    def analyze_pros_cons(self, state: JobPilotState) -> dict[str, object]:
        extractor = self.dependencies.pros_cons_extractor
        if extractor is None:
            return {}
        results, errors = self._extract(state, extractor, "analyze_pros_cons", state["job_errors"])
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
                progress("calculate_matches", index=job.job_index, score=matches[-1].score)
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
        job_gaps = {}
        errors = list(state["errors"])
        for index, job in jobs.items():
            if index not in matches:
                continue
            try:
                job_gaps[index] = self.dependencies.gap_analyzer.analyze(job, matches[index])
            except JobPilotError as exc:
                errors.append(f"岗位 {index + 1} 的技能差距证据不足，已保留评分。")
                log_event(
                    logger,
                    "workflow.gap.failed",
                    job_index=index,
                    status="failed",
                    error_type=type(exc).__name__,
                    level=logging.WARNING,
                )
        updates: dict[str, object] = {"job_gaps": job_gaps, "errors": errors}
        if selected not in jobs or selected not in matches:
            updates["skill_gaps"] = []
            updates["errors"] = [
                *errors,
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
            updates.update(self.analyze_gap({**state, **updates}))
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
        if target in {"match_results", "skill_gaps"}:
            selected = state["selected_job_index"]
            failed = {
                int(parts[2])
                for issue in state["validation_issues"]
                if (parts := issue.split(":"))[:2] == ["match_results", "job"]
                and len(parts) > 2
                and parts[2].isdigit()
            }
            if target == "match_results":
                if not failed and selected is not None:
                    failed.add(selected)
                updates["match_results"] = [
                    m for m in state["match_results"] if m.job_index not in failed
                ]
                updates["match_errors"] = {
                    **state["match_errors"],
                    **{i: "匹配结果未通过一致性校验" for i in failed},
                }
            if target == "skill_gaps" or any(
                i.startswith("skill_gaps:") for i in state["validation_issues"]
            ):
                failed.add(selected)
            updates["job_gaps"] = {
                i: gaps for i, gaps in state["job_gaps"].items() if i not in failed
            }
            if selected in failed:
                updates.update(
                    skill_gaps=[], retrieved_context=[], learning_plan=None, resume_suggestions=[]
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
