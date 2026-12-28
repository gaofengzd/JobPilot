"""Job-tailored resume variants: draft, review, finalise and fork (R09)."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.schemas.candidate import CandidateProfile, Education, Experience, Project
from app.schemas.common import EvidenceRef
from app.schemas.job import JobProfile
from app.schemas.library import JobDraft
from app.schemas.report import FinalReport, ResumeSuggestion
from app.services.library import LibraryStore
from app.utils.resume_files import ResumeDocument
from tests.test_api import services


def make_candidate():
    return CandidateProfile(
        education=[Education(school="某大学", degree="本科", major="计算机")],
        skills=["Python", "FastAPI", "Vue"],
        projects=[
            Project(
                name="项目A",
                description="检索项目",
                technologies=["Python", "FastAPI"],
                achievements=["用 Python 和 FastAPI 实现检索接口。"],
            ),
            Project(
                name="项目B",
                description="看板项目",
                technologies=["Vue"],
                achievements=["用 Vue 完成看板。"],
            ),
        ],
        experiences=[
            Experience(
                company="甲公司",
                role="后端实习生",
                description="负责后端接口的开发与维护。",
                technologies=[],
                achievements=["负责接口开发。"],
            )
        ],
        evidence=[],
    )


def make_suggestion(original, suggested):
    return ResumeSuggestion(
        original_text=original,
        suggested_text=suggested,
        reason="对齐目标岗位",
        candidate_evidence=[EvidenceRef(source_id="resume:test", quote=original, locator="line:1")],
    )


def build_run(tmp_path, suggestions=None, candidate=None):
    store = LibraryStore(tmp_path / "variants.sqlite3")
    resume = store.add_resume(
        "CV-A",
        ResumeDocument(
            source_id="resume:test",
            text="负责接口开发。\n用 Python 和 FastAPI 实现检索接口。\n用 Vue 完成看板。",
            lines=(
                ("line:1", "负责接口开发。"),
                ("line:2", "用 Python 和 FastAPI 实现检索接口。"),
                ("line:3", "用 Vue 完成看板。"),
            ),
        ),
        activate=False,
    )
    job = store.add_job(
        JobDraft(
            text="JD-A：后端开发，要求 FastAPI。", source=None, title="后端开发", company="甲公司"
        )
    )
    report = FinalReport(
        request_id="r",
        status="partial",
        candidate_profile=candidate or make_candidate(),
        job_profiles=[
            JobProfile(
                job_index=0,
                title="后端开发",
                required_skills=["FastAPI"],
                preferred_skills=["Docker"],
            )
        ],
        match_results=[],
        selected_job_index=0,
        resume_suggestions=suggestions if suggestions is not None else [],
    )
    run = store.add_run(resume.id, "CV-A", [job], report, {})
    return run


def client(tmp_path):
    return TestClient(create_app(services(), library_path=tmp_path / "variants.sqlite3"))


def test_create_deterministic_draft(tmp_path):
    run = build_run(
        tmp_path, [make_suggestion("负责接口开发。", "负责核心接口开发并优化响应耗时。")]
    )
    c = client(tmp_path)
    created = c.post(f"/library/runs/{run.id}/variants/0", json={})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["state"] == "draft"
    assert body["revision"] == 1
    titles = [section["title"] for section in body["document"]["sections"]]
    assert "教育经历" in titles and "项目经历" in titles and "技能" in titles
    assert len(body["changes"]) == 1
    assert body["changes"][0]["guard"]["verdict"] == "pass"


def test_accept_and_reject_then_approve(tmp_path):
    run = build_run(
        tmp_path,
        [
            make_suggestion("负责接口开发。", "负责核心接口开发并优化响应耗时。"),
            make_suggestion("用 Vue 完成看板。", "用 Vue 完成看板，性能提升 30%。"),
        ],
    )
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    changes = {change["change_id"]: change for change in variant["changes"]}
    assert len(changes) == 2
    blocked = [change for change in variant["changes"] if change["guard"]["verdict"] == "block"]
    assert len(blocked) == 1

    # Approve while pending changes remain must fail.
    assert c.post(f"/library/variants/{variant['id']}/approve").status_code == 422

    accepted_id = next(
        cid for cid, change in changes.items() if change["guard"]["verdict"] == "pass"
    )
    rejected_id = next(
        cid for cid, change in changes.items() if change["guard"]["verdict"] == "block"
    )
    patched = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [
                {"op": "accept", "change_id": accepted_id},
                {"op": "reject", "change_id": rejected_id},
            ],
        },
    )
    assert patched.status_code == 200, patched.text
    decisions = {change["change_id"]: change["decision"] for change in patched.json()["changes"]}
    assert decisions[accepted_id] == "accepted"
    assert decisions[rejected_id] == "rejected"

    approved = c.post(f"/library/variants/{variant['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["state"] == "approved"
    # Double-approve is idempotent.
    again = c.post(f"/library/variants/{variant['id']}/approve")
    assert again.status_code == 200
    assert again.json()["state"] == "approved"


def test_reject_restores_original_bullet(tmp_path):
    run = build_run(
        tmp_path, [make_suggestion("负责接口开发。", "负责核心接口开发并优化响应耗时。")]
    )
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    change_id = variant["changes"][0]["change_id"]
    c.patch(
        f"/library/variants/{variant['id']}",
        json={"expected_revision": 1, "operations": [{"op": "accept", "change_id": change_id}]},
    )
    accepted = c.get(f"/library/variants/{variant['id']}").json()
    bullet_text = next(
        bullet["text"]
        for section in accepted["document"]["sections"]
        for entry in section["entries"]
        for bullet in entry["bullets"]
        if bullet["bullet_id"] == accepted["changes"][0]["bullet_id"]
    )
    assert bullet_text == "负责核心接口开发并优化响应耗时。"

    c.patch(
        f"/library/variants/{variant['id']}",
        json={"expected_revision": 2, "operations": [{"op": "reject", "change_id": change_id}]},
    )
    rejected = c.get(f"/library/variants/{variant['id']}").json()
    bullet_text = next(
        bullet["text"]
        for section in rejected["document"]["sections"]
        for entry in section["entries"]
        for bullet in entry["bullets"]
        if bullet["bullet_id"] == rejected["changes"][0]["bullet_id"]
    )
    assert bullet_text == "负责接口开发。"


def test_edit_with_invented_number_is_rejected(tmp_path):
    run = build_run(
        tmp_path, [make_suggestion("负责接口开发。", "负责核心接口开发并优化响应耗时。")]
    )
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    change_id = variant["changes"][0]["change_id"]
    resp = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [
                {"op": "edit", "change_id": change_id, "edited_text": "负责接口开发，提速 40%。"}
            ],
        },
    )
    assert resp.status_code == 422


def test_reorder_and_hide_entry(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    entries = [entry for section in variant["document"]["sections"] for entry in section["entries"]]
    project_entry = next(entry for entry in entries if entry["kind"] == "project")
    resp = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [
                {"op": "hide", "entry_id": project_entry["entry_id"]},
                {"op": "reorder", "entry_id": project_entry["entry_id"], "order": 99},
            ],
        },
    )
    assert resp.status_code == 200
    refreshed = resp.json()
    found = next(
        entry
        for section in refreshed["document"]["sections"]
        for entry in section["entries"]
        if entry["entry_id"] == project_entry["entry_id"]
    )
    assert found["hidden"] is True


def test_concurrent_edit_returns_409(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    entries = [entry for section in variant["document"]["sections"] for entry in section["entries"]]
    entry_id = entries[0]["entry_id"]
    resp = c.patch(
        f"/library/variants/{variant['id']}",
        json={"expected_revision": 99, "operations": [{"op": "hide", "entry_id": entry_id}]},
    )
    assert resp.status_code == 409


def test_fork_from_approved_variant(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    c.post(f"/library/variants/{variant['id']}/approve")
    forked = c.post(f"/library/variants/{variant['id']}/fork")
    assert forked.status_code == 201
    assert forked.json()["state"] == "draft"
    assert forked.json()["parent_id"] == variant["id"]


def test_accept_original_rechecks_guard_after_legal_edit(tmp_path):
    run = build_run(tmp_path, [make_suggestion("负责接口开发。", "负责接口开发，提升 20%。")])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    change_id = variant["changes"][0]["change_id"]
    edited = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [
                {"op": "edit", "change_id": change_id, "edited_text": "负责核心接口开发。"}
            ],
        },
    )
    assert edited.status_code == 200, edited.text
    accepted = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 2,
            "operations": [{"op": "accept", "change_id": change_id}],
        },
    )
    assert accepted.status_code == 422
    assert c.post(f"/library/variants/{variant['id']}/approve").status_code == 200
    exported = c.get(f"/library/variants/{variant['id']}/export?fmt=md")
    assert "负责核心接口开发" in exported.text
    assert "20%" not in exported.text


def test_reject_fragment_restores_complete_original_bullet(tmp_path):
    run = build_run(tmp_path, [make_suggestion("Python、FastAPI", "Python、FastAPI 熟练")])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    assert len(variant["changes"]) == 1
    change_id = variant["changes"][0]["change_id"]
    rejected = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [{"op": "reject", "change_id": change_id}],
        },
    )
    assert rejected.status_code == 200, rejected.text
    skill = next(
        bullet
        for section in rejected.json()["document"]["sections"]
        for entry in section["entries"]
        if entry["kind"] == "skill"
        for bullet in entry["bullets"]
    )
    assert skill["text"] == "Python、FastAPI、Vue"


def test_duplicate_source_text_is_not_automatically_replaced(tmp_path):
    candidate = make_candidate()
    candidate.projects[0].achievements = ["重复原句", "重复原句"]
    run = build_run(tmp_path, [make_suggestion("重复原句", "改写原句")], candidate=candidate)
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={})
    assert variant.status_code == 201
    assert variant.json()["changes"] == []


def test_approve_expected_revision_conflict(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    conflict = c.post(f"/library/variants/{variant['id']}/approve", json={"expected_revision": 99})
    assert conflict.status_code == 409
    assert (
        c.post(
            f"/library/variants/{variant['id']}/approve", json={"expected_revision": 1}
        ).status_code
        == 200
    )
    assert (
        c.post(
            f"/library/variants/{variant['id']}/approve", json={"expected_revision": 1}
        ).status_code
        == 200
    )


def test_confirmed_fact_becomes_independent_review_entry(tmp_path):
    from app.schemas.dossier import FactContent, FactDraft
    from app.services.dossier import DossierStore

    run = build_run(tmp_path, [])
    dossier = DossierStore(LibraryStore(tmp_path / "variants.sqlite3"))
    fact = dossier.add_fact(
        FactDraft(
            kind="project",
            group_id="独立事实项目",
            content=FactContent(summary="独立事实原句"),
            source_type="manual",
        )
    )
    dossier.confirm_fact(fact.id)
    c = client(tmp_path)
    created = c.post(
        f"/library/runs/{run.id}/variants/0",
        json={
            "fact_refs": [{"fact_id": str(fact.id), "revision": 1}],
        },
    )
    assert created.status_code == 201, created.text
    entries = [
        entry for section in created.json()["document"]["sections"] for entry in section["entries"]
    ]
    fact_entry = next(entry for entry in entries if entry["entry_id"].startswith("fact-"))
    assert fact_entry["heading"] == "独立事实项目"
    assert fact_entry["protected"]["fact_id"] == str(fact.id)
    assert fact_entry["protected"]["revision"] == "1"
    assert fact_entry["bullets"][0]["text"] == "独立事实原句"
