"""Skill definitions explain gaps in place; workbench runs no longer plan learning."""

import logging
from dataclasses import dataclass, field, replace
from uuid import UUID

from fastapi.testclient import TestClient

from app.agents.gap_analyzer import GapAnalyzer
from app.agents.learning_planner import EMPTY_RETRIEVAL_WARNING, LearningPlanner
from app.agents.resume_optimizer import ResumeOptimizer
from app.agents.skill_explainer import SkillExplainer
from app.api.dependencies import ApiServices
from app.api.main import create_app
from app.business.batch_analyzer import BatchAnalyzer
from app.business.matching_engine import MatchingEngine
from app.graph.nodes import WorkflowDependencies
from app.graph.workflow import build_workflow
from app.schemas.gap import IndexedSkillDefinition, SkillDefinitionDraft, SkillExplanationItem
from app.schemas.learning import LearningPlan, RetrievedDocument
from app.schemas.report import FinalReport
from tests.test_api import CapturingResumeParser, services, settings
from tests.test_workflow import CountingRetriever, StaticJDAnalyzer


@dataclass
class DraftLLM:
    entries: list[tuple[int, str | None]]
    prompts: list[str] = field(default_factory=list)

    def structured(self, schema, *, instruction, text, request_id):
        assert schema is SkillDefinitionDraft
        self.prompts.append(text)
        return SkillDefinitionDraft(
            definitions=[
                IndexedSkillDefinition(index=index, definition=definition)
                for index, definition in self.entries
            ]
        )


@dataclass
class CountingPlanner(LearningPlanner):
    calls: list[int] = field(default_factory=list)

    def plan(self, *, job_index, gaps, documents):
        self.calls.append(job_index)
        return super().plan(job_index=job_index, gaps=gaps, documents=documents)


def items(*skills: str) -> list[SkillExplanationItem]:
    return [
        SkillExplanationItem(skill=skill, jd_context=f"Required skills: {skill}")
        for skill in skills
    ]


def test_definitions_follow_request_index_when_model_reorders_or_omits_entries():
    explainer = SkillExplainer(DraftLLM([(2, "Rust 是系统编程语言。"), (0, "Hermes 是消息协议。")]))
    result = explainer.explain(items("Hermes", "Go", "Rust"), request_id="req-explain")
    assert result.definitions == ["Hermes 是消息协议。", None, "Rust 是系统编程语言。"]
    assert '"index": 1' in explainer.llm.prompts[0] and '"skill": "Go"' in explainer.llm.prompts[0]


def test_advice_links_duplicates_and_out_of_range_entries_are_rejected():
    explainer = SkillExplainer(
        DraftLLM(
            [
                (0, "建议先阅读官方教程并完成练习。"),
                (1, "详见 https://example.com/docker"),
                (1, "Docker 是容器工具。"),
                (2, None),
                (7, "越界条目不应被采用。"),
            ]
        )
    )
    result = explainer.explain(items("Go", "Docker", "Kafka"), request_id="req-reject")
    assert result.definitions == [None, None, None]


def test_explanation_logs_counts_without_definition_text(caplog):
    caplog.set_level(logging.INFO, logger="jobpilot")
    explainer = SkillExplainer(DraftLLM([(1, "Go 是编译型语言。")]))
    explainer.explain(items("Rust", "Go"), request_id="req-log")
    events = {record.getMessage(): record for record in caplog.records if record.name == "jobpilot"}
    assert events["skills.explanations.started"].item_count == 2
    completed = events["skills.explanations.completed"]
    assert (completed.status, completed.explained_count, completed.item_count) == ("partial", 1, 2)
    assert "Go 是编译型语言" not in caplog.text


def test_explain_endpoint_validates_batches_and_reports_missing_service():
    client = TestClient(create_app(services()))
    unavailable = client.post(
        "/library/skills/explain", json={"items": [items("Docker")[0].model_dump()]}
    )
    assert unavailable.status_code == 503, unavailable.text
    assert unavailable.json()["detail"] == "技能解释服务暂不可用"
    oversized = {"items": [item.model_dump() for item in items(*["Skill"] * 9)]}
    for payload in ({"items": []}, oversized):
        assert client.post("/library/skills/explain", json=payload).status_code == 422


def test_explain_endpoint_returns_index_aligned_definitions_and_request_id():
    injected = replace(
        services(),
        skill_explainer=SkillExplainer(DraftLLM([(1, "Docker 是容器工具。"), (0, None)])),
    )
    client = TestClient(create_app(injected))
    response = client.post(
        "/library/skills/explain",
        json={"items": [item.model_dump() for item in items("Go", "Docker")]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"definitions": [None, "Docker 是容器工具。"]}
    assert response.headers["X-Request-ID"]


def workbench_services(planner, retriever, jd):
    matching, batch = MatchingEngine(), BatchAnalyzer()
    parser = CapturingResumeParser()
    dependencies = WorkflowDependencies(
        resume_parser=parser,
        jd_analyzer=jd,
        matching_engine=matching,
        gap_analyzer=GapAnalyzer(),
        batch_analyzer=batch,
        learning_planner=planner,
        resume_optimizer=ResumeOptimizer(),
        retriever=retriever,
    )
    return ApiServices(
        settings=settings(max_jobs=2),
        resume_parser=parser,
        jd_analyzer=jd,
        matching_engine=matching,
        batch_analyzer=batch,
        workflow=build_workflow(dependencies),
    )


def test_workbench_runs_skip_retrieval_and_learning_but_keep_gaps_and_resume_suggestions(tmp_path):
    planner, retriever, jd = CountingPlanner(), CountingRetriever([]), StaticJDAnalyzer()
    client = TestClient(
        create_app(
            workbench_services(planner, retriever, jd), library_path=tmp_path / "library.sqlite3"
        )
    )
    resume = client.post("/library/resumes", json={"name": "A", "text": "Skills: Python"}).json()
    instant = client.post(
        "/library/runs/instant",
        json={"resume_id": resume["id"], "jobs": [{"text": "Python,Docker"}], "need_advice": True},
    )
    assert instant.status_code == 200, instant.text
    report = instant.json()
    assert report["status"] == "success"
    assert [gap["skill"] for gap in report["skill_gaps"]] == ["Docker"]
    assert report["learning_plan"] is None and report["retrieved_context"] == []
    assert report["resume_suggestions"][0]["original_text"] == "Built a Python API"
    assert not any(EMPTY_RETRIEVAL_WARNING in warning for warning in report["warnings"])
    job = client.post("/library/jobs", json={"text": "Python,Docker"}).json()
    saved = client.post(
        "/library/runs",
        json={"resume_id": resume["id"], "job_ids": [job["id"]], "need_advice": True},
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["report"]["learning_plan"] is None
    assert saved.json()["report"]["resume_suggestions"]
    assert retriever.calls == [] and planner.calls == []


def test_legacy_agent_route_still_plans_learning_from_retrieved_chunks():
    planner, retriever, jd = CountingPlanner(), CountingRetriever([]), StaticJDAnalyzer()
    client = TestClient(create_app(workbench_services(planner, retriever, jd)))
    response = client.post(
        "/agent/run",
        json={"resume_text": "Skills: Python", "raw_jobs": ["Python,Docker"], "need_advice": True},
    )
    assert response.status_code == 200, response.text
    assert [task["skill"] for task in response.json()["learning_plan"]["tasks"]] == ["Docker"]
    assert retriever.calls == ["Docker"] and planner.calls == [0]


def test_detail_route_strips_legacy_learning_plan_and_warnings_from_cached_report(tmp_path):
    path = tmp_path / "library.sqlite3"
    app = create_app(services(max_jobs=2), library_path=path)
    client = TestClient(app)
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    slots = [
        client.post("/library/jobs", json={"text": text}).json()["id"]
        for text in ["Python", "Python,Docker"]
    ]
    run = client.post("/library/runs", json={"resume_id": resume["id"], "job_ids": slots}).json()
    route = f"/library/runs/{run['id']}"
    current = client.post(f"{route}/detail/1")
    assert current.status_code == 200, current.text
    assert current.json()["learning_plan"] is None and current.json()["resume_suggestions"]
    learning_warning = "Docker: " + EMPTY_RETRIEVAL_WARNING
    other_warning = "岗位 1 的优缺点提取失败，已省略：Synthetic failure."
    legacy = FinalReport.model_validate_json(current.text).model_copy(
        update={
            "learning_plan": LearningPlan(job_index=1),
            "retrieved_context": [
                RetrievedDocument(
                    doc_id="docker", chunk_id="docker:0", content="Docker guide", source="docker.md"
                )
            ],
            "warnings": [learning_warning, other_warning],
        }
    )
    app.state.library.save_detail(UUID(run["id"]), 1, legacy)
    stripped = client.post(f"{route}/detail/1")
    assert stripped.status_code == 200, stripped.text
    body = stripped.json()
    assert body["learning_plan"] is None and body["retrieved_context"] == []
    assert body["warnings"] == [other_warning]
    assert body["resume_suggestions"] == current.json()["resume_suggestions"]
