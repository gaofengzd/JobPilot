"""Answer memory: scope priority, sensitivity, expiry and cross-company isolation (R08)."""

from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.services.dossier import normalize_question
from tests.test_api import services


def client(tmp_path):
    return TestClient(create_app(services(), library_path=tmp_path / "answers.sqlite3"))


def add(c, **overrides):
    payload = {
        "question": "最快到岗时间",
        "answer": "下周一",
        "scope": "general",
        "sensitivity": "normal",
    }
    payload.update(overrides)
    return c.post("/library/answers", json=payload)


def test_normalize_question_synonyms_and_case():
    assert normalize_question("  最快到岗时间 ") == "到岗时间"
    assert normalize_question("何时能到岗") == "到岗时间"
    assert normalize_question("期望薪资") == "薪资"


def test_resolve_scope_priority_job_company_general(tmp_path):
    c = client(tmp_path)
    job_id = str(uuid4())
    add(c, answer="通用答案")
    add(c, scope="company", scope_ref="甲公司", answer="甲公司答案")
    job = add(c, scope="job", scope_ref=job_id, answer="本岗位答案").json()

    resolved = c.post(
        "/library/answers/resolve",
        json={"question": "最快到岗时间", "job_id": job_id, "company": "甲公司"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["answer"]["id"] == job["id"]


def test_resolve_does_not_match_across_companies(tmp_path):
    c = client(tmp_path)
    add(c, scope="company", scope_ref="乙公司", answer="乙公司答案")
    result = c.post(
        "/library/answers/resolve", json={"question": "最快到岗时间", "company": "甲公司"}
    ).json()
    assert result["status"] == "missing"


def test_sensitive_answer_is_not_stored_and_needs_confirmation(tmp_path):
    c = client(tmp_path)
    saved = add(c, question="身份证号", answer="110101199001011234", sensitivity="sensitive")
    assert saved.status_code == 201
    entry = saved.json()
    assert entry["answer"] == ""
    assert entry["sensitivity"] == "sensitive"

    result = c.post("/library/answers/resolve", json={"question": "身份证号"}).json()
    assert result["status"] == "needs_confirmation"
    assert "本人填写" in result["reason"]


def test_expired_answer_needs_confirmation(tmp_path):
    c = client(tmp_path)
    add(c, valid_until=(date.today() - timedelta(days=1)).isoformat())
    result = c.post("/library/answers/resolve", json={"question": "最快到岗时间"}).json()
    assert result["status"] == "needs_confirmation"
    assert "过期" in result["reason"]


def test_conflicting_answers_need_confirmation(tmp_path):
    c = client(tmp_path)
    add(c, answer="下周一")
    add(c, answer="下周三")
    result = c.post("/library/answers/resolve", json={"question": "最快到岗时间"}).json()
    assert result["status"] == "needs_confirmation"
    assert "冲突" in result["reason"]


def test_answer_update_delete_round_trip(tmp_path):
    c = client(tmp_path)
    entry = add(c, answer="旧答案").json()
    updated = c.patch(f"/library/answers/{entry['id']}", json={"answer": "新答案"})
    assert updated.status_code == 200
    assert updated.json()["answer"] == "新答案"
    assert updated.json()["revision"] == 2
    assert c.delete(f"/library/answers/{entry['id']}").status_code == 204
    assert (
        c.post("/library/answers/resolve", json={"question": "最快到岗时间"}).json()["status"]
        == "missing"
    )
