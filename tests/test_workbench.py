"""Deterministic preference checks and historical report reuse."""

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.business.workbench import compare_conditions
from app.schemas.workbench import Preferences
from tests.test_api import CapturingResumeParser, services
from tests.test_workflow import StaticJDAnalyzer

CONDITION_CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "eval/datasets/hard_condition_cases.json").read_text(
        encoding="utf-8"
    )
)


def test_preferences_keep_optional_and_ambiguous_conditions_unknown():
    mine = Preferences(city="上海", days_per_week=3, months=4, available_from=date(2026, 12, 15))
    checks = compare_conditions(
        "软件实习\n工作地点：上海市浦东新区\n每周至少到岗 5 天\n"
        "实习 6 个月优先\n最晚到岗：2026年12月20日",
        mine,
        4,
    )
    assert [c.status for c in checks] == ["fit", "conflict", "unknown", "fit"]
    assert checks[1].evidence.quote == "每周至少到岗 5 天"
    assert checks[1].evidence.source_id == "job:4"
    assert checks[1].evidence.locator == "line:3"
    assert checks[2].evidence is None
    contradictory = compare_conditions(
        "每周至少到岗 2 天\n每周至少到岗 5 天",
        Preferences(days_per_week=3),
        0,
    )
    assert contradictory[0].status == "unknown"


def test_details_reuse_original_job_index_and_do_not_extract_again(tmp_path):
    parser = CapturingResumeParser()
    jd = StaticJDAnalyzer()
    path = tmp_path / "library.sqlite3"
    app = create_app(services(resume_parser=parser, jd_analyzer=jd, max_jobs=3), library_path=path)
    client = TestClient(app)
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    slots = [
        client.post("/library/jobs", json={"text": text}).json()["id"]
        for text in ["Python", "Python,Docker"]
    ]
    run = client.post(
        "/library/runs",
        json={"resume_id": resume["id"], "job_ids": slots, "preferences": {"city": "上海"}},
    )
    assert run.status_code == 201, run.text
    assert run.json()["conditions"]["1"][0]["status"] == "unknown"
    route = f"/library/runs/{run.json()['id']}"
    assert client.delete(f"/library/resumes/{resume['id']}").status_code == 204
    detail = client.post(f"{route}/detail/1")
    assert detail.status_code == 200, detail.text
    # Detail runs keep resume suggestions for the selected posting but no learning plan.
    assert detail.json()["learning_plan"] is None and detail.json()["retrieved_context"] == []
    assert detail.json()["resume_suggestions"]
    assert detail.json()["match_results"] == run.json()["report"]["match_results"]
    assert len(parser.source_ids) == 1 and jd.calls == [0, 1]
    prep = client.get(f"{route}/prepare/1")
    assert prep.status_code == 200
    assert "Docker" not in prep.json()["intro"]
    assert prep.json()["priority_gaps"][0]["skill"] == "Docker"
    assert client.post(f"{route}/detail/1").json() == detail.json()
    assert client.get(route).json()["detail_reports"]["1"] == detail.json()
    assert client.get(f"{route}/prepare/3").status_code == 404


def test_tracking_survives_restart_and_remains_separate_from_interest(tmp_path):
    path = tmp_path / "library.sqlite3"
    client = TestClient(create_app(library_path=path))
    job = client.post("/library/jobs", json={"text": "Python"}).json()
    identity = job["id"]
    route = f"/library/applications/{identity}"
    updated = client.put(
        route,
        json={"stage": "interview", "deadline": "2026-12-20", "note": "prepare REST API example"},
    )
    assert updated.status_code == 200, updated.text
    restarted = TestClient(create_app(library_path=path))
    assert restarted.get("/library/applications").json() == [updated.json()]
    assert restarted.get("/library/jobs").json()[0]["interest"] == "pending"
    assert restarted.put(route, json={"stage": "other"}).status_code == 422
    assert restarted.delete(f"/library/jobs/{identity}").status_code == 204
    assert restarted.get("/library/applications").json() == []
    assert restarted.put(route, json={"stage": "ready"}).status_code == 404


def test_interview_is_grounded_and_labels_skill_gap_as_practice(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "library.sqlite3"))
    resume = client.post("/library/resumes", json={"name": "A", "text": "Python"}).json()
    job = client.post("/library/jobs", json={"text": "Python,Docker"}).json()
    run = client.post("/library/runs", json={"resume_id": resume["id"], "job_ids": [job["id"]]})
    assert run.status_code == 201, run.text
    route = f"/library/runs/{run.json()['id']}/interview/0"
    result = client.get(route)
    assert result.status_code == 200, result.text
    questions = result.json()["questions"]
    grounded = [q for q in questions if q["resume_evidence"]]
    assert grounded and "Python" in grounded[0]["question"]
    gap = next(q for q in questions if "Docker" in q["question"])
    assert not gap["resume_evidence"] and gap["jd_evidence"] and gap["needs_personal_example"]
    assert client.get(route).json() == result.json()


@pytest.mark.parametrize("case", CONDITION_CASES, ids=lambda case: case["id"])
def test_hard_condition_eval(case):
    preferences = Preferences.model_validate(case["preferences"])
    (check,) = compare_conditions(case["jd"], preferences, 2)
    assert check.status == case["status"]
    refs = [check.evidence, *check.additional_evidence] if check.evidence else []
    assert [ref.quote for ref in refs] == case["quotes"]
    assert all(ref.source_id == "job:2" for ref in refs)
    assert all(ref.locator == f"line:{case.get('line', 1)}" for ref in refs)
