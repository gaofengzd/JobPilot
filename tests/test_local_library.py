"""Exercise SQLite with a real FastAPI app and injected analysis services."""

import sqlite3
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.main import create_app
from tests.test_api import services
from tests.test_resume_parser import write_text_pdf
from tests.test_workflow import StaticJDAnalyzer


def test_reopen_mark_compare_and_recover_original_report(tmp_path):
    path = tmp_path / "library.sqlite3"
    client = TestClient(create_app(services(max_jobs=5), library_path=path))
    ids = [
        client.post("/library/jobs", json={"text": body}).json()["id"]
        for body in ["Python", "Python,Docker", "Python,SQL", "Python,Git", "Python,Redis"]
    ]
    for job_id in ids[:2]:
        marked = client.patch(
            f"/library/jobs/{job_id}", json={"interest": "interested", "note": "keep"}
        )
        assert marked.status_code == 200
    resume = client.post(
        "/library/resumes", json={"name": "Backend", "text": "Skills: Python"}
    ).json()
    saved = client.post(
        "/library/runs", json={"resume_id": resume["id"], "job_ids": ids, "need_advice": False}
    )
    assert saved.status_code == 201, saved.text
    run = saved.json()
    assert run["report"]["batch_statistics"]["valid_jobs"] == 5
    assert run["resume_id"] == resume["id"]

    restarted = TestClient(create_app(services(max_jobs=5), library_path=path))
    assert len(restarted.get("/library/runs").json()) == 1
    jobs = restarted.get("/library/jobs").json()
    assert {job["id"] for job in jobs if job["interest"] == "interested"} == set(ids[:2])
    label = "Kubernetes,博士及以上学历"
    changed = restarted.patch(f"/library/jobs/{ids[1]}/label", json={"label": label})
    assert changed.status_code == 200
    assert changed.json()["text"] == "Python,Docker"
    new = restarted.post("/library/jobs", json={"text": "Python,FastAPI"}).json()
    new_run = restarted.post(
        "/library/runs", json={"resume_id": resume["id"], "job_ids": [*ids[:2], new["id"]]}
    )
    assert new_run.status_code == 201
    updated = new_run.json()
    assert updated["job_count"] == 3
    assert updated["jobs"][1]["card_label"] == label
    assert updated["report"]["job_profiles"][1]["required_skills"] == ["Python", "Docker"]
    assert updated["report"]["match_results"][1] == run["report"]["match_results"][1]
    assert updated["conditions"]["1"] == run["conditions"]["1"] == []
    assert restarted.delete(f"/library/jobs/{ids[0]}").status_code == 204
    recovered = restarted.get(f"/library/runs/{run['id']}")
    assert recovered.json() == run


def test_resume_upload_round_trip_preserves_pdf_locators(tmp_path):
    pdf = tmp_path / "public-resume.pdf"
    write_text_pdf(pdf, ["Skills: Python"])
    original = pdf.read_bytes()
    path = tmp_path / "library.sqlite3"
    app = create_app(services(), library_path=path)
    client = TestClient(app)
    response = client.post(
        "/library/resumes/file?activate=true", files={"file": (pdf.name, original)}
    )
    assert response.status_code == 201
    resume = response.json()
    assert resume["has_original_file"] is True
    identity = resume["id"]
    document = app.state.library.resume(UUID(identity))[1]
    assert document.locate_quote("Python") == "page:1 line:1"

    restarted = TestClient(create_app(services(), library_path=path))
    assert restarted.get("/library/resumes/active").json() == resume
    preview_url = f"/library/resumes/{identity}/preview"
    preview = restarted.get(preview_url)
    assert preview.status_code == 200
    assert preview.content == original
    assert preview.headers["content-type"] == "application/pdf"
    assert preview.headers["cache-control"] == "no-store"
    assert preview.headers["content-disposition"] == "attachment"

    assert restarted.delete(f"/library/resumes/{identity}").status_code == 204
    assert restarted.get("/library/resumes").json() == []
    assert restarted.get(preview_url).status_code == 404
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM resume_files").fetchone()[0] == 0


def test_current_resume_survives_restart_and_failed_replacement(tmp_path):
    path = tmp_path / "library.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    assert client.get("/library/resumes/active").json() is None
    first = client.post(
        "/library/resumes?activate=true", json={"name": "First", "text": "Python"}
    ).json()
    job = client.post("/library/jobs", json={"text": "Python"}).json()
    saved = client.post(
        "/library/runs", json={"resume_id": first["id"], "job_ids": [job["id"]]}
    ).json()
    failed = client.post(
        "/library/resumes/file?activate=true", files={"file": ("broken.pdf", b"not a pdf")}
    )
    assert failed.status_code in {400, 422}, failed.text
    assert client.get("/library/resumes/active").json() == first

    second = client.post(
        "/library/resumes/file?activate=true", files={"file": ("new.txt", b"Python and Git")}
    ).json()
    restarted = TestClient(create_app(services(), library_path=path))
    assert restarted.get("/library/resumes/active").json() == second
    assert restarted.get(f"/library/runs/{saved['id']}").json() == saved
    assert restarted.delete(f"/library/resumes/{second['id']}").status_code == 204
    assert restarted.get("/library/resumes/active").json() is None
    assert restarted.put(f"/library/resumes/active/{first['id']}").json() == first


def test_current_resume_migrates_latest_legacy_version(tmp_path):
    path = tmp_path / "old.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    client.post("/library/resumes", json={"name": "Old", "text": "Python"})
    latest = client.post("/library/resumes", json={"name": "Latest", "text": "Python"}).json()
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE current_resume")
    assert client.get("/library/resumes/active").json() == latest


def test_single_draft_preview_leaves_library_and_history_empty(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "library.sqlite3"))
    resume = client.post(
        "/library/resumes?activate=true", json={"name": "A", "text": "Python"}
    ).json()
    result = client.post(
        "/library/runs/preview",
        json={
            "resume_id": resume["id"],
            "job": {"text": "Python"},
            "preferences": {"days_per_week": 3},
        },
    )
    assert result.status_code == 200, result.text
    assert result.json()["report"]["status"] == "success"
    assert result.json()["conditions"]["0"][0]["status"] == "unknown"
    assert client.get("/library/jobs").json() == []
    assert client.get("/library/runs").json() == []


def test_retry_uses_original_draft_and_resume_and_preserves_failed_report(tmp_path):
    class OverlappingJD(StaticJDAnalyzer):
        def analyze(self, text, **kwargs):
            profile = super().analyze(text, **kwargs)
            if profile.job_index == 1:
                return profile.model_copy(update={"preferred_skills": ["py"]})
            return profile

    path = tmp_path / "library.sqlite3"
    client = TestClient(
        create_app(services(jd_analyzer=OverlappingJD(), max_jobs=3), library_path=path)
    )
    resume = client.post(
        "/library/resumes?activate=true", json={"name": "Original", "text": "Python"}
    ).json()
    jobs = [
        client.post(
            "/library/jobs", json={"text": text, "source": f"https://example.com/jobs/{index}"}
        ).json()
        for index, text in enumerate(["Python", "Python,Git", "Python,Docker"])
    ]
    marked = client.patch(f"/library/jobs/{jobs[1]['id']}/label", json={"label": "Kubernetes"})
    assert marked.status_code == 200
    jobs[1] = marked.json()
    response = client.post(
        "/library/runs", json={"resume_id": resume["id"], "job_ids": [job["id"] for job in jobs]}
    )
    assert response.status_code == 201, response.text
    original = response.json()
    assert original["status"] == "partial"
    assert set(original["report"]["match_errors"]) == {"1"}
    assert [m["job_index"] for m in original["report"]["match_results"]] == [0, 2]

    client.post("/library/resumes?activate=true", json={"name": "New", "text": "Git"})
    client.post(
        "/library/jobs?replace_existing=true",
        json={"text": "New JD", "source": jobs[1]["source"]},
    )
    original_route = f"/library/runs/{original['id']}"
    assert client.post(original_route + "/retry/0").status_code == 409
    retried = client.post(original_route + "/retry/1")
    assert retried.status_code == 201, retried.text
    recovered = retried.json()
    assert recovered["status"] == "success"
    assert recovered["resume_id"] == resume["id"]
    assert recovered["jobs"] == [jobs[1]]
    assert recovered["report"]["job_profiles"][0]["required_skills"] == ["Python", "Git"]
    assert client.get(original_route).json() == original
    assert client.delete(f"/library/resumes/{resume['id']}").status_code == 204
    assert client.post(original_route + "/retry/1").status_code == 409


def test_instant_and_archived_analysis_use_saved_resume_without_reupload(tmp_path):
    path = tmp_path / "library.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    first = client.post(
        "/library/resumes/file?activate=true", files={"file": ("first.txt", b"Python")}
    ).json()
    job = client.post("/library/jobs", json={"text": "Python"}).json()
    mark = client.patch(f"/library/jobs/{job['id']}", json={"interest": "archived"})
    assert mark.status_code == 200
    label = client.patch(
        f"/library/jobs/{job['id']}/label", json={"label": "不相关的 Kubernetes 岗位"}
    )
    assert label.status_code == 200
    payload = {"resume_id": first["id"], "jobs": [{"text": "Python"}], "need_advice": False}
    result = client.post("/library/runs/instant", json=payload)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "success"
    assert client.get("/library/runs").json() == []
    saved = client.post("/library/runs", json={"resume_id": first["id"], "job_ids": [job["id"]]})
    assert saved.status_code == 201, saved.text
    assert saved.json()["jobs"][0]["interest"] == "archived"
    assert saved.json()["report"]["status"] == "success"
    assert saved.json()["report"]["match_results"] == result.json()["match_results"]
    second = client.post(
        "/library/resumes?activate=true", json={"name": "Second", "text": "Python and Git"}
    ).json()
    assert client.get("/library/resumes/active").json() == second
    assert client.post("/library/runs/instant", json=payload).status_code == 200
    assert client.delete(f"/library/resumes/{first['id']}").status_code == 204
    assert client.post("/library/runs/instant", json=payload).status_code == 404


def test_card_label_defaults_validates_and_survives_reopen(tmp_path):
    path = tmp_path / "library.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    original = "招聘后端实习生，负责接口实现、联调、测试、维护及线上问题排查。"
    job = client.post(
        "/library/jobs",
        json={"text": f"职位描述\n{original}", "source": "https://example.com/jobs/1"},
    ).json()
    assert job["card_label"] == original[:20]
    job_route = f"/library/jobs/{job['id']}"
    client.patch(job_route, json={"interest": "archived", "note": "old note"})
    mark = "关注接口联调和测试。\n" + "后端实习记录。" * 50
    changed = client.patch(job_route + "/label", json={"label": mark})
    assert changed.status_code == 200, changed.text
    assert changed.json()["card_label"] == mark
    assert changed.json()["note"] == "old note"
    assert changed.json()["interest"] == "archived"
    restarted = TestClient(create_app(services(), library_path=path))
    assert restarted.get("/library/jobs").json() == [changed.json()]
    revised = restarted.post(
        "/library/jobs?replace_existing=true",
        json={"text": "职位描述\n新的实习机会", "source": job["source"], "title": "测试实习"},
    ).json()
    assert revised["card_label"] == mark
    revisions = restarted.get(job_route + "/revisions").json()
    assert revisions[0]["card_label"] == mark
    assert revisions[0]["text"] == job["text"]
    reset = restarted.patch(job_route + "/label", json={"label": ""})
    assert reset.json()["card_label"] == "测试实习"
    assert reset.json()["note"] == "old note"


def test_legacy_description_table_preserves_values_and_accepts_long_edits(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    job = client.post("/library/jobs", json={"text": "Python"}).json()
    job_id = job["id"]
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE job_card_labels")
        db.execute(
            "CREATE TABLE job_card_labels ("
            "job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE, "
            "label TEXT NOT NULL CHECK (length(label) BETWEEN 1 AND 20))"
        )
        db.execute("INSERT INTO job_card_labels VALUES (?, ?)", (job_id, "已有岗位描述"))
    assert client.get("/library/jobs").json()[0]["card_label"] == "已有岗位描述"
    edited = "重新补充的职位描述。\n" + "保留面试关注点。" * 80
    response = client.patch(f"/library/jobs/{job_id}/label", json={"label": edited})
    assert response.status_code == 200, response.text
    reopened = TestClient(create_app(services(), library_path=path))
    assert reopened.get("/library/jobs").json()[0]["card_label"] == edited


def test_text_file_previews_preserve_uploaded_bytes(tmp_path):
    client = TestClient(create_app(services(), library_path=tmp_path / "library.sqlite3"))
    original = b"\xef\xbb\xbf  Skills: Python\r\n\r\n- FastAPI\r\n"
    for name in ("resume.md", "resume.txt"):
        saved = client.post("/library/resumes/file", files={"file": (name, original)}).json()
        assert saved["has_original_file"] is True
        preview = client.get(f"/library/resumes/{saved['id']}/preview")
        assert preview.status_code == 200
        assert preview.content == original
        assert preview.headers["content-type"].startswith("text/plain")


def test_legacy_resume_preview_serves_only_saved_text(tmp_path):
    pdf = tmp_path / "legacy.pdf"
    write_text_pdf(pdf, ["Skills: Python"])
    path = tmp_path / "legacy.sqlite3"
    client = TestClient(create_app(services(), library_path=path))
    saved = client.post(
        "/library/resumes/file?activate=true", files={"file": (pdf.name, pdf.read_bytes())}
    ).json()
    assert saved["has_original_file"] is True
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE resume_files")
    restarted = TestClient(create_app(services(), library_path=path))
    active = restarted.get("/library/resumes/active").json()
    assert active["id"] == saved["id"]
    assert active["has_original_file"] is False
    preview = restarted.get(f"/library/resumes/{saved['id']}/preview")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("text/plain")
    assert preview.text == "Skills: Python"
