"""Dossier: profile persistence and project-fact lifecycle (R08)."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.schemas.candidate import CandidateProfile, Project
from app.schemas.common import EvidenceRef
from app.schemas.dossier import ProfileUpdate
from app.schemas.library import SavedRun
from app.schemas.report import FinalReport
from app.schemas.workbench import Preferences
from app.services.dossier import DossierStore, fact_candidates
from app.services.library import LibraryStore
from tests.test_api import services


def client(tmp_path):
    return TestClient(create_app(services(), library_path=tmp_path / "dossier.sqlite3"))


# ---------------------------------------------------------------- profile


def test_profile_starts_empty_and_round_trips(tmp_path):
    c = client(tmp_path)
    initial = c.get("/library/profile")
    assert initial.status_code == 200
    body = initial.json()
    assert body["revision"] == 0
    assert body["preferences"] == {
        "city": None,
        "days_per_week": None,
        "months": None,
        "available_from": None,
    }

    updated = c.put(
        "/library/profile",
        json={
            "expected_revision": 0,
            "preferences": {
                "city": "上海",
                "days_per_week": 3,
                "months": 6,
                "available_from": None,
            },
            "contact": {"email": "me@example.com"},
            "target_roles": ["后端实习"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["revision"] == 1
    assert updated.json()["preferences"]["days_per_week"] == 3


def test_profile_clearing_fields_does_not_restore_old_values(tmp_path):
    c = client(tmp_path)
    c.put(
        "/library/profile",
        json={
            "expected_revision": 0,
            "preferences": {
                "city": "北京",
                "days_per_week": 5,
                "months": None,
                "available_from": None,
            },
            "contact": {"phone": "13800000000"},
            "target_roles": ["前端实习"],
        },
    )
    cleared = c.put(
        "/library/profile",
        json={
            "expected_revision": 1,
            "preferences": {
                "city": None,
                "days_per_week": None,
                "months": None,
                "available_from": None,
            },
            "contact": {},
            "target_roles": [],
        },
    )
    assert cleared.status_code == 200
    body = cleared.json()
    assert body["preferences"]["city"] is None
    assert body["contact"]["phone"] is None
    assert body["contact"]["email"] is None
    assert body["target_roles"] == []


def test_profile_revision_conflict_returns_409(tmp_path):
    c = client(tmp_path)
    payload = {
        "preferences": {"city": "上海", "days_per_week": 3, "months": 6, "available_from": None},
        "contact": {},
        "target_roles": [],
    }
    assert c.put("/library/profile", json={"expected_revision": 0, **payload}).status_code == 200
    stale = c.put("/library/profile", json={"expected_revision": 0, **payload})
    assert stale.status_code == 409
    assert stale.json()["detail"]["revision"] == 1


# ----------------------------------------------------------------- facts


def test_manual_fact_lifecycle_with_revisions(tmp_path):
    c = client(tmp_path)
    created = c.post(
        "/library/facts",
        json={
            "kind": "project",
            "group_id": "project:检索服务",
            "content": {
                "summary": "检索服务",
                "technologies": ["Python", "FastAPI"],
                "results": [],
            },
            "source_type": "manual",
        },
    )
    assert created.status_code == 201, created.text
    fact = created.json()
    assert fact["current"]["state"] == "pending"
    assert fact["active_revision"] == 1

    confirmed = c.post(f"/library/facts/{fact['id']}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["current"]["state"] == "confirmed"
    assert confirmed.json()["active_revision"] == 1

    edited = c.patch(
        f"/library/facts/{fact['id']}",
        json={
            "expected_revision": 1,
            "content": {
                "summary": "检索服务",
                "technologies": ["Python", "FastAPI", "Redis"],
                "results": [],
            },
        },
    )
    assert edited.status_code == 200
    assert edited.json()["active_revision"] == 2
    assert edited.json()["current"]["state"] == "pending"
    assert len(edited.json()["revisions"]) == 2


def test_fact_revision_conflict_and_archival(tmp_path):
    c = client(tmp_path)
    fact = c.post(
        "/library/facts",
        json={
            "kind": "skill",
            "group_id": "skill:FastAPI",
            "content": {"summary": "FastAPI"},
            "source_type": "manual",
        },
    ).json()
    stale = c.patch(
        f"/library/facts/{fact['id']}",
        json={"expected_revision": 99, "content": {"summary": "FastAPI"}},
    )
    assert stale.status_code == 409

    assert c.delete(f"/library/facts/{fact['id']}").status_code == 204
    assert all(f["id"] != fact["id"] for f in c.get("/library/facts").json())


def test_resume_fact_rejects_cross_project_evidence(tmp_path):
    c = client(tmp_path)
    resume = c.post(
        "/library/resumes",
        json={
            "name": "CV-A",
            "text": "项目 P1：用 Python 和 FastAPI 实现检索接口。\n项目 P2：用 Vue 完成看板。",
        },
    ).json()
    # A fact claiming P2 must not pass verification against a P1 quote.
    bad = c.post(
        "/library/facts",
        json={
            "kind": "project",
            "group_id": "project:P2",
            "content": {"summary": "P2", "technologies": ["Vue"], "results": []},
            "source_type": "resume",
            "resume_id": resume["id"],
            "evidence": {
                "source_id": "resume:0",
                "quote": "用 Python 和 FastAPI 实现检索接口。",
                "locator": "line:1",
            },
        },
    )
    assert bad.status_code == 422

    ok = c.post(
        "/library/facts",
        json={
            "kind": "project",
            "group_id": "project:P2",
            "content": {"summary": "P2", "technologies": ["Vue"], "results": []},
            "source_type": "resume",
            "resume_id": resume["id"],
            "evidence": {
                "source_id": "resume:0",
                "quote": "项目 P2：用 Vue 完成看板。",
                "locator": "line:2",
            },
        },
    )
    assert ok.status_code == 201, ok.text


def test_confirm_fails_after_resume_or_material_deleted(tmp_path):
    c = client(tmp_path)
    resume = c.post("/library/resumes", json={"name": "CV", "text": "项目 P1：用 Python。"}).json()
    fact = c.post(
        "/library/facts",
        json={
            "kind": "project",
            "group_id": "project:P1",
            "content": {"summary": "P1", "technologies": ["Python"], "results": []},
            "source_type": "resume",
            "resume_id": resume["id"],
            "evidence": {
                "source_id": "resume:0",
                "quote": "项目 P1：用 Python。",
                "locator": "line:1",
            },
        },
    ).json()
    assert c.delete(f"/library/resumes/{resume['id']}").status_code == 204
    assert c.post(f"/library/facts/{fact['id']}/confirm").status_code == 422


# -------------------------------------------------------------- candidates


def test_fact_candidates_derive_without_model():
    resume_id = uuid4()
    profile = CandidateProfile(
        skills=["Python"],
        projects=[
            Project(
                name="P1",
                description="用 Python 和 FastAPI 实现检索接口。",
                technologies=["Python", "FastAPI"],
                achievements=[],
            ),
            Project(
                name="P2", description="用 Vue 完成看板。", technologies=["Vue"], achievements=[]
            ),
        ],
        evidence=[
            EvidenceRef(
                source_id="resume:0",
                quote="项目 P1：用 Python 和 FastAPI 实现检索接口。",
                locator="line:1",
            ),
            EvidenceRef(source_id="resume:0", quote="项目 P2：用 Vue 完成看板。", locator="line:2"),
        ],
    )
    report = FinalReport(request_id="r", status="partial", candidate_profile=profile)
    run = SavedRun(
        id=uuid4(),
        resume_id=resume_id,
        resume_name="CV-A",
        created_at="2026-01-01T00:00:00+00:00",
        job_count=0,
        status="partial",
        jobs=[],
        report=report,
        conditions={},
    )
    candidates = fact_candidates(run)
    by_group = {c.group_id: c for c in candidates}
    assert by_group["project:P1"].evidence.quote == "项目 P1：用 Python 和 FastAPI 实现检索接口。"
    assert by_group["project:P2"].evidence.quote == "项目 P2：用 Vue 完成看板。"
    assert by_group["skill:Python"].kind == "skill"


def test_store_migration_applies_once_and_is_idempotent(tmp_path):
    path = tmp_path / "migrate.sqlite3"
    dossier = DossierStore(LibraryStore(path))
    assert dossier.profile().revision == 0
    dossier.save_profile(ProfileUpdate(expected_revision=0, preferences=Preferences(city="上海")))
    # Reopen the same file; the profile survives and migrations do not duplicate.
    reopened = DossierStore(LibraryStore(path))
    assert reopened.profile().revision == 1
    assert reopened.profile().preferences.city == "上海"
