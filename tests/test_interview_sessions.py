"""Interview sessions, company notes and practice (R13.1–13.3, 13.5–13.6)."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.schemas.candidate import CandidateProfile, Education, Experience, Project
from app.schemas.common import EvidenceRef
from app.schemas.job import JobProfile
from app.schemas.library import JobDraft
from app.schemas.match import MatchResult
from app.schemas.report import FinalReport
from app.services.library import LibraryStore
from app.utils.resume_files import ResumeDocument
from tests.test_api import services


def make_candidate():
    return CandidateProfile(
        education=[Education(school="某大学", degree="本科", major="计算机")],
        skills=["Python"],
        projects=[
            Project(
                name="P1",
                description="检索项目",
                technologies=["Python"],
                achievements=["用 Python 实现检索接口。"],
            )
        ],
        experiences=[
            Experience(
                company="甲公司",
                role="后端实习生",
                description="负责接口开发。",
                technologies=[],
                achievements=["负责接口开发。"],
            )
        ],
        evidence=[
            EvidenceRef(source_id="resume:0", quote="用 Python 实现检索接口。", locator="line:1")
        ],
    )


def build_run(tmp_path):
    store = LibraryStore(tmp_path / "interviews.sqlite3")
    resume = store.add_resume(
        "CV-A",
        ResumeDocument(
            source_id="resume:test",
            text="用 Python 实现检索接口。",
            lines=(("line:1", "用 Python 实现检索接口。"),),
        ),
        activate=False,
    )
    job = store.add_job(
        JobDraft(
            text="JD-A：后端开发，要求 Python。", source=None, title="后端开发", company="甲公司"
        )
    )
    report = FinalReport(
        request_id="r",
        status="partial",
        candidate_profile=make_candidate(),
        job_profiles=[
            JobProfile(
                job_index=0, title="后端开发", required_skills=["Python"], preferred_skills=[]
            )
        ],
        match_results=[
            MatchResult(
                job_index=0,
                matched_required_skills=["Python"],
                required_skill_coverage=1.0,
                preferred_skill_coverage=0.0,
                project_similarity=0.5,
                project_similarity_available=True,
                score=70.0,
            )
        ],
        selected_job_index=0,
    )
    run = store.add_run(resume.id, "CV-A", [job], report, {})
    return run, job


def client(tmp_path):
    return TestClient(create_app(services(), library_path=tmp_path / "interviews.sqlite3"))


def test_create_session_via_run(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    resp = c.post("/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["job_id"] == str(job.id)
    assert body["variant_id"] is None
    assert "无实投版本" in body["plan"]["source_label"]
    assert body["plan"]["questions"]


def test_create_session_via_attempt_uses_frozen_variant(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    c.post(f"/library/variants/{variant['id']}/approve")
    attempt = c.post(
        f"/library/applications/{job.id}/attempts",
        json={"variant_id": variant["id"], "variant_revision": variant["revision"]},
    ).json()
    resp = c.post("/library/interview-sessions", json={"attempt_id": attempt["id"]})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["variant_id"] == variant["id"]
    assert body["variant_revision"] == variant["revision"]
    assert "已投版本" in body["plan"]["source_label"]
    sessions = c.get(f"/library/interview-sessions?attempt_id={attempt['id']}").json()
    assert len(sessions) == 1 and sessions[0]["id"] == body["id"]


def test_company_notes_crud(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    note = c.post(
        f"/library/jobs/{job.id}/company-notes",
        json={"title": "公司业务", "excerpt": "主营业务为云服务。", "observed_on": "2026-12-21"},
    ).json()
    assert note["category"] == "company_fact"
    listed = c.get(f"/library/jobs/{job.id}/company-notes").json()
    assert len(listed) == 1
    patched = c.patch(
        f"/library/company-notes/{note['id']}",
        json={"expected_revision": 1, "excerpt": "主营业务为企业级云服务。"},
    )
    assert patched.status_code == 200
    assert "企业级" in patched.json()["excerpt"]
    assert c.delete(f"/library/company-notes/{note['id']}").status_code == 204
    assert c.get(f"/library/jobs/{job.id}/company-notes").json() == []


def test_answer_debrief_and_export(tmp_path):
    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()
    question_id = session["plan"]["questions"][0]["question_id"]
    answer = c.post(
        f"/library/interview-sessions/{session['id']}/answers",
        json={"question_id": question_id, "answer": "我在 P1 项目中用 Python 实现了检索接口。"},
    )
    assert answer.status_code == 201, answer.text
    assert answer.json()["question_id"] == question_id

    debrief = c.post(
        f"/library/interview-sessions/{session['id']}/debrief",
        json={
            "actual_questions": ["项目经历"],
            "reflection": "需要补充结果数据。",
            "todos": ["补充量化结果"],
        },
    )
    assert debrief.status_code == 200
    assert debrief.json()["debrief"]["todos"] == ["补充量化结果"]

    restored = c.get(f"/library/interview-sessions/{session['id']}").json()
    assert len(restored["turns"]) == 1
    assert restored["debrief"]["reflection"] == "需要补充结果数据。"

    exported = c.get(f"/library/interview-sessions/{session['id']}/export.md")
    assert exported.status_code == 200
    assert "面试复盘" in exported.text


def test_delete_session(tmp_path):
    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()
    assert c.delete(f"/library/interview-sessions/{session['id']}").status_code == 204
    assert c.get(f"/library/interview-sessions/{session['id']}").status_code == 404


def test_sensitive_debrief_answer_is_not_duplicated_in_session_json(tmp_path):
    import sqlite3

    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()
    sentinel = "SENSITIVE-DEBRIEF-VALUE"
    response = c.post(
        f"/library/interview-sessions/{session['id']}/debrief",
        json={
            "actual_questions": [],
            "reflection": "保留复盘正文",
            "todos": [],
            "save_as_answer": {
                "question": "身份证号",
                "answer": sentinel,
                "sensitivity": "sensitive",
            },
        },
    )
    assert response.status_code == 200, response.text
    assert sentinel not in response.text
    assert c.get(f"/library/interview-sessions/{session['id']}").text.find(sentinel) == -1
    assert sentinel not in c.get(f"/library/interview-sessions/{session['id']}/export.md").text
    with sqlite3.connect(tmp_path / "interviews.sqlite3") as db:
        stored = db.execute(
            "SELECT debrief_json FROM interview_sessions WHERE id = ?", (session["id"],)
        ).fetchone()[0]
        answer = db.execute("SELECT answer FROM answer_entries").fetchone()[0]
    assert sentinel not in stored
    assert answer == ""


def test_debrief_and_dossier_writes_roll_back_together(tmp_path, monkeypatch):
    import sqlite3

    import pytest

    from app.services.dossier import DossierStore

    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic transaction failure")

    monkeypatch.setattr(DossierStore, "add_answer", fail)
    with pytest.raises(RuntimeError):
        c.post(
            f"/library/interview-sessions/{session['id']}/debrief",
            json={
                "actual_questions": [],
                "reflection": "不应部分保存",
                "todos": [],
                "save_as_fact": {
                    "kind": "project",
                    "group_id": "P1",
                    "content": {"summary": "不应保存"},
                    "source_type": "manual",
                },
                "save_as_answer": {"question": "普通问题", "answer": "触发失败"},
            },
        )
    with sqlite3.connect(tmp_path / "interviews.sqlite3") as db:
        assert (
            db.execute(
                "SELECT debrief_json FROM interview_sessions WHERE id = ?", (session["id"],)
            ).fetchone()[0]
            is None
        )
        assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == 0


def test_v5_debrief_migration_removes_nested_sensitive_commands(tmp_path):
    import json
    import sqlite3

    from app.services.library import SCHEMA, LibraryStore, timestamp

    path = tmp_path / "old-v5.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.executescript("""
            CREATE TABLE application_kits (
                id TEXT PRIMARY KEY, run_id TEXT NOT NULL, job_index INTEGER NOT NULL,
                job_id TEXT NOT NULL, variant_id TEXT, variant_revision INTEGER,
                revision INTEGER NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE kit_items (
                id TEXT PRIMARY KEY, kit_id TEXT NOT NULL, kind TEXT NOT NULL,
                body TEXT NOT NULL, fact_refs_json TEXT NOT NULL, status TEXT NOT NULL,
                needs_confirmation_json TEXT NOT NULL, revision INTEGER NOT NULL,
                sort INTEGER NOT NULL);
            CREATE TABLE application_attempts (
                id TEXT PRIMARY KEY, job_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
                variant_id TEXT, variant_revision INTEGER, kit_id TEXT, applied_at TEXT,
                channel TEXT, outcome TEXT, closed_at TEXT, revision INTEGER NOT NULL);
            CREATE TABLE reminders (
                id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL, due_at TEXT NOT NULL,
                timezone TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL);
            CREATE TABLE interview_sessions (
                id TEXT PRIMARY KEY, attempt_id TEXT, run_id TEXT NOT NULL,
                job_index INTEGER NOT NULL, job_id TEXT NOT NULL, variant_id TEXT,
                plan_json TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL,
                debrief_json TEXT, created_at TEXT NOT NULL);
            CREATE TABLE interview_turns (
                id TEXT PRIMARY KEY, session_id TEXT NOT NULL, question_id TEXT NOT NULL,
                answer TEXT NOT NULL, feedback_json TEXT NOT NULL, created_at TEXT NOT NULL);
        """)
        for version in range(1, 6):
            db.execute("INSERT INTO schema_migrations VALUES (?, ?)", (version, timestamp()))
        payload = {
            "actual_questions": [],
            "reflection": "保留这段复盘",
            "todos": [],
            "save_as_answer": {"question": "身份证号", "answer": "OLD-SENSITIVE"},
        }
        db.execute(
            "INSERT INTO interview_sessions VALUES (?, NULL, ?, 0, ?, NULL, ?, 'closed', 1, ?, ?)",
            ("old-session", "old-run", "old-job", "{}", json.dumps(payload), timestamp()),
        )
    with LibraryStore(path).connection() as db:
        stored = db.execute(
            "SELECT debrief_json FROM interview_sessions WHERE id = 'old-session'"
        ).fetchone()[0]
        assert "OLD-SENSITIVE" not in stored
        assert json.loads(stored)["reflection"] == "保留这段复盘"
        assert db.execute("SELECT 1 FROM schema_migrations WHERE version = 6").fetchone()
