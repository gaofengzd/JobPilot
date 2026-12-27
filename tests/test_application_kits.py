"""Application kit assembly, editing and export (R11.5–11.8)."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.schemas.candidate import CandidateProfile, Education, Experience, Project
from app.schemas.dossier import AnswerDraft, FactContent, FactDraft
from app.schemas.job import JobProfile
from app.schemas.library import JobDraft
from app.schemas.report import FinalReport
from app.services.dossier import DossierStore
from app.services.library import LibraryStore
from app.utils.resume_files import ResumeDocument
from tests.test_api import services


def make_candidate():
    return CandidateProfile(
        education=[Education(school="某大学", degree="本科", major="计算机")],
        skills=["Python", "FastAPI"],
        projects=[
            Project(
                name="项目A",
                description="检索项目",
                technologies=["Python", "FastAPI"],
                achievements=["用 Python 和 FastAPI 实现检索接口。"],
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
        evidence=[],
    )


def build_run(tmp_path):
    store = LibraryStore(tmp_path / "kits.sqlite3")
    resume = store.add_resume(
        "CV-A",
        ResumeDocument(
            source_id="resume:test",
            text="负责接口开发。\n用 Python 和 FastAPI 实现检索接口。",
            lines=(("line:1", "负责接口开发。"), ("line:2", "用 Python 和 FastAPI 实现检索接口。")),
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
        candidate_profile=make_candidate(),
        job_profiles=[
            JobProfile(
                job_index=0, title="后端开发", required_skills=["FastAPI"], preferred_skills=[]
            )
        ],
        match_results=[],
        selected_job_index=0,
    )
    run = store.add_run(resume.id, "CV-A", [job], report, {})
    return run, job


def client(tmp_path):
    return TestClient(create_app(services(), library_path=tmp_path / "kits.sqlite3"))


def _confirmed_fact(tmp_path, store=None) -> str:
    store = store or LibraryStore(tmp_path / "kits.sqlite3")
    dossier = DossierStore(store)
    fact = dossier.add_fact(
        FactDraft(
            kind="experience",
            group_id="experience:后端实习",
            content=FactContent(summary="负责接口开发"),
            source_type="manual",
        )
    )
    dossier.confirm_fact(fact.id)
    return str(fact.id)


def _answer(tmp_path, store=None) -> str:
    store = store or LibraryStore(tmp_path / "kits.sqlite3")
    dossier = DossierStore(store)
    entry = dossier.add_answer(AnswerDraft(question="到岗时间", answer="一个月内", scope="general"))
    return str(entry.id)


def _approved_variant(c, run_id):
    variant = c.post(f"/library/runs/{run_id}/variants/0", json={}).json()
    c.post(f"/library/variants/{variant['id']}/approve")
    return variant


def test_create_local_kit_with_greeting(tmp_path):
    run, _ = build_run(tmp_path)
    fact_id = _confirmed_fact(tmp_path)
    c = client(tmp_path)
    variant = _approved_variant(c, run.id)
    resp = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={
            "variant_id": variant["id"],
            "variant_revision": variant["revision"],
            "channels": ["greeting", "cover_letter"],
            "selected_fact_refs": [{"fact_id": fact_id, "revision": 1}],
            "selected_answer_ids": [],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["state"] == "draft"
    assert len(body["items"]) == 2
    greeting = next(item for item in body["items"] if item["kind"] == "greeting")
    assert "后端开发" in greeting["body"]
    assert greeting["status"] == "ready"


def test_kit_requires_approved_variant(tmp_path):
    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    draft = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    resp = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={"variant_id": draft["id"], "variant_revision": 1, "channels": ["greeting"]},
    )
    assert resp.status_code == 422


def test_greeting_without_experience_needs_confirmation(tmp_path):
    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    resp = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={"channels": ["greeting"]},
    )
    assert resp.status_code == 201
    greeting = resp.json()["items"][0]
    assert greeting["status"] == "needs_confirmation"
    assert any("经历" in item for item in greeting["needs_confirmation"])


def test_edit_approve_and_export_zip(tmp_path):
    run, _ = build_run(tmp_path)
    fact_id = _confirmed_fact(tmp_path)
    c = client(tmp_path)
    variant = _approved_variant(c, run.id)
    kit = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={
            "variant_id": variant["id"],
            "variant_revision": variant["revision"],
            "channels": ["greeting"],
            "selected_fact_refs": [{"fact_id": fact_id, "revision": 1}],
        },
    ).json()
    item = kit["items"][0]
    patched = c.patch(
        f"/library/kits/{kit['id']}/items/{item['item_id']}",
        json={"expected_revision": 1, "body": "您好，我对后端开发岗位很感兴趣。"},
    )
    assert patched.status_code == 200
    assert patched.json()["items"][0]["body"].startswith("您好")

    approved = c.post(f"/library/kits/{kit['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["state"] == "approved"

    exported = c.get(f"/library/kits/{kit['id']}/export")
    assert exported.status_code == 200
    assert exported.headers["content-type"] == "application/zip"


def test_export_rejected_while_draft(tmp_path):
    run, _ = build_run(tmp_path)
    fact_id = _confirmed_fact(tmp_path)
    c = client(tmp_path)
    variant = _approved_variant(c, run.id)
    kit = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={
            "variant_id": variant["id"],
            "variant_revision": variant["revision"],
            "channels": ["greeting"],
            "selected_fact_refs": [{"fact_id": fact_id, "revision": 1}],
        },
    ).json()
    assert c.get(f"/library/kits/{kit['id']}/export").status_code == 422


def test_qa_channel_per_question(tmp_path):
    run, _ = build_run(tmp_path)
    answer_id = _answer(tmp_path)
    c = client(tmp_path)
    resp = c.post(
        f"/library/runs/{run.id}/kits/0",
        json={
            "channels": ["qa"],
            "questions": ["到岗时间", "期望薪资"],
            "selected_answer_ids": [answer_id],
        },
    )
    assert resp.status_code == 201
    qa_items = [item for item in resp.json()["items"] if item["kind"] == "qa"]
    assert len(qa_items) == 2
    bodies = "\n".join(item["body"] for item in qa_items)
    assert "到岗时间" in bodies
    assert "期望薪资" in bodies
    # 到岗时间 has a confirmed answer; 期望薪资 does not, so it needs confirmation.
    to岗 = next(item for item in qa_items if "到岗时间" in item["body"])
    salary = next(item for item in qa_items if "期望薪资" in item["body"])
    assert to岗["status"] == "ready"
    assert salary["status"] == "needs_confirmation"
