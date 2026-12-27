"""JobPilot workbench regression cases for the seven development rounds."""

from fastapi.testclient import TestClient

from app.agents.resume_optimizer import ResumeOptimizer, _is_valid_suggestion
from app.api.main import create_app
from app.schemas.candidate import CandidateProfile, Experience
from app.schemas.common import EvidenceRef
from app.schemas.job import JobProfile
from tests.test_api import services


def test_internship_cannot_borrow_metrics_from_another_quote():
    quote = "使用 Python 开发订单处理接口，负责部署。"
    candidate = CandidateProfile(
        skills=["Python"],
        experiences=[Experience(role="实习生", description=quote)],
        evidence=[
            EvidenceRef(source_id="resume:text", locator=f"line:{i}", quote=q)
            for i, q in enumerate([quote, "优化推荐服务，吞吐量提高30%"], 1)
        ],
    )
    job = JobProfile(
        job_index=0,
        title="开发",
        required_skills=["Python"],
        evidence=[EvidenceRef(source_id="job:0", locator="line:1", quote="Python")],
    )

    class Draft:
        called = False

        def structured(self, schema, **kwargs):
            self.called = True
            return schema.model_validate(
                {
                    "suggestions": [
                        {
                            "evidence_index": 0,
                            "suggested_text": "重构订单 API 后吞吐量提高30%",
                            "reason": "量化",
                        }
                    ]
                }
            )

    model = Draft()
    assert ResumeOptimizer(model).optimize(candidate, job, []) == []
    assert model.called


def test_live_search_api_cannot_imply_pydantic_or_restful():
    quote = "Project: Search API Built a Search API using Python and FastAPI."

    def valid(text):
        return _is_valid_suggestion(
            original_text=quote, suggested_text=text, gap_skills=[], allowed_numbers=set()
        )

    assert not valid("基于 Python 和 FastAPI 构建搜索接口，定义 RESTful 路由。")
    assert not valid("使用 Pydantic 校验搜索接口请求。")
    assert valid("使用 Python 和 FastAPI 构建搜索接口（[待补充：实测 QPS]）。")


def test_instant_keeps_preferences(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "test.db"))
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    report = client.post(
        "/library/runs/instant",
        json={
            "resume_id": resume["id"],
            "jobs": [{"text": "Python,每周至少到岗 5 天"}],
            "preferences": {"days_per_week": 3},
            "need_advice": False,
        },
    )
    assert report.status_code == 200
    assert any(c["status"] == "conflict" for c in report.json()["conditions"]["0"])
    assert client.get("/library/runs").json() == []


def test_reordered_jobs_reuse_facts_without_mutating_sources():
    from app.services.memo import CachedJob
    from tests.test_workflow import StaticJDAnalyzer

    analyzer = StaticJDAnalyzer()
    cached = CachedJob(analyzer)
    first = cached.analyze("Python", job_index=1, source_id="job:1", request_id="a")
    again = cached.analyze("Python", job_index=0, source_id="job:0", request_id="b")
    assert first.evidence[0].source_id == "job:1"
    assert again.evidence[0].source_id == "job:0"
    assert again.job_index == 0 and analyzer.calls == [1]
