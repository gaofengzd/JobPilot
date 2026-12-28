import json
from threading import Barrier
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.graph.nodes import WorkflowNodes
from tests.test_api import services
from tests.test_workflow import StaticJDAnalyzer


def test_stream_and_reuse(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "db"))
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    response = client.post(
        "/library/runs/instant",
        json={"resume_id": resume["id"], "jobs": [{"text": "Python"}], "need_advice": False},
        headers={"Accept": "text/event-stream"},
    )
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert events[0]["stage"] == "validate_input"
    assert events[-1]["type"] == "result"
    result = events[-1]["data"]
    url = f"/library/runs/instant/{result['detail_token']}/detail/"
    assert client.post(url + "1").status_code == 404
    detail = client.post(url + "0")
    assert detail.status_code == 200
    assert detail.json()["match_results"] == result["match_results"]
    assert client.get("/library/runs").json() == []


def test_parallel_extract_in_input_order():
    barrier = Barrier(2, timeout=5)

    class Parallel(StaticJDAnalyzer):
        def analyze(self, *args, **kwargs):
            barrier.wait()
            return super().analyze(*args, **kwargs)

    nodes = WorkflowNodes(SimpleNamespace(job_workers=2, jd_analyzer=Parallel()))
    result = nodes.analyze_jobs(
        {"raw_jobs": ["Python", "Java"], "job_sources": [], "request_id": "test"}
    )
    assert [job.job_index for job in result["job_profiles"]] == [0, 1]


def test_lru_capacity_and_model_scoped_job_cache():
    from types import SimpleNamespace

    from app.schemas.job import JobProfile
    from app.services.memo import CachedJob, Memo

    memo = Memo("test", 2)
    memo.put("a", 1)
    memo.put("b", 2)
    memo.put("c", 3)
    assert memo.get("a") is None
    assert memo.get("b") == 2 and memo.get("c") == 3

    class Analyzer:
        def __init__(self, model):
            self.llm = SimpleNamespace(
                settings=SimpleNamespace(llm_model=model, llm_structured_method="function_calling")
            )
            self.calls = 0

        def analyze(self, text, **kwargs):
            self.calls += 1
            return JobProfile(job_index=0, title=text)

    first = CachedJob(Analyzer("model-a"))
    second = CachedJob(Analyzer("model-b"))
    for index in range(129):
        first.analyze(f"job-{index}", job_index=index, source_id="s", request_id="r")
    second.analyze("job-0", job_index=0, source_id="s", request_id="r")
    assert first.analyzer.calls == 129
    assert second.analyzer.calls == 1
    assert len(first.memo.entries) == 128


def test_analysis_operation_id_replays_saved_and_instant_results(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "db"))
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    job = client.post("/library/jobs", json={"text": "Python"}).json()
    payload = {
        "resume_id": resume["id"],
        "job_ids": [job["id"]],
        "need_advice": False,
        "operation_id": "run-once",
    }
    first = client.post("/library/runs", json=payload)
    second = client.post("/library/runs", json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/library/runs").json()) == 1
    status = client.get("/library/operations/run-once")
    assert status.json()["state"] == "completed"
    assert status.json()["resource_id"] == first.json()["id"]
    other_job = client.post("/library/jobs", json={"text": "Python,Docker"}).json()
    conflict = client.post("/library/runs", json={**payload, "job_ids": [other_job["id"]]})
    assert conflict.status_code == 409

    instant_payload = {
        "resume_id": resume["id"],
        "jobs": [{"text": "Python"}],
        "need_advice": False,
        "operation_id": "instant-once",
    }
    initial = client.post("/library/runs/instant", json=instant_payload)
    replay = client.post("/library/runs/instant", json=instant_payload)
    assert initial.status_code == replay.status_code == 200
    assert replay.json()["state"] == "completed"
    assert replay.json()["resource_id"] == initial.json()["detail_token"]


def test_instant_detail_token_expires_after_fifteen_minutes(tmp_path, monkeypatch):
    import app.api.routes.library as library_routes

    now = [0.0]
    monkeypatch.setattr(library_routes, "monotonic", lambda: now[0])
    client = TestClient(create_app(services(), library_path=tmp_path / "db"))
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    report = client.post(
        "/library/runs/instant",
        json={
            "resume_id": resume["id"],
            "jobs": [{"text": "Python"}],
            "need_advice": False,
        },
    ).json()
    now[0] = 901.0
    response = client.post(f"/library/runs/instant/{report['detail_token']}/detail/0")
    assert response.status_code == 410
