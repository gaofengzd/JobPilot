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
