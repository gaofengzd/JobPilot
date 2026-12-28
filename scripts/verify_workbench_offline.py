import json
import socket
import sqlite3
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

import httpx
import uvicorn

from app.api.main import create_app
from app.services.library import INCREMENTAL_MIGRATIONS, SCHEMA, timestamp
from tests.test_api import services

ROOT = Path(__file__).resolve().parents[1]


class RecordingModel:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def structured(self, schema, **kwargs):
        self.calls.append({"schema": schema.__name__, "request_id": kwargs.get("request_id")})
        raise AssertionError("离线工作台验收不应调用模型")


def prepare_legacy_database(path: Path) -> None:
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        for version, statements in INCREMENTAL_MIGRATIONS[:5]:
            for statement in statements:
                db.execute(statement)
            db.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, timestamp()),
            )


def run_offline_verification(*, legacy: bool = False) -> dict[str, object]:
    with (
        TemporaryDirectory(prefix="verify-workbench-", dir=ROOT / "log") as tmp,
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        model = RecordingModel()
        injected = replace(services(max_jobs=3), llm=model)
        database = Path(tmp) / "synthetic.sqlite3"
        if legacy:
            prepare_legacy_database(database)
        app = create_app(injected, library_path=database)
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 20
            while not server.started:
                if not thread.is_alive() or monotonic() > deadline:
                    raise RuntimeError("Temporary offline API failed to start")
                sleep(0.05)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=20, trust_env=False
            ) as client:
                assert client.get("/health").status_code == 200
                profile = client.get("/library/profile")
                assert profile.status_code == 200 and profile.json()["revision"] == 0
                resume_response = client.post(
                    "/library/resumes?activate=true",
                    json={"name": "合成简历", "text": "Skills: Python"},
                )
                assert resume_response.status_code == 201, resume_response.text
                resume_id = resume_response.json()["id"]
                job_ids = []
                for text in ("Python,Docker", "Python,LangGraph"):
                    response = client.post("/library/jobs", json={"text": text})
                    assert response.status_code == 201, response.text
                    job_ids.append(response.json()["id"])
                run_response = client.post(
                    "/library/runs",
                    json={"resume_id": resume_id, "job_ids": job_ids, "need_advice": False},
                )
                assert run_response.status_code == 201, run_response.text
                run = run_response.json()
                assert run["job_count"] == 2
                assert len(run["jobs"]) == 2
                assert run["report"]["match_results"]
                reread = client.get(f"/library/runs/{run['id']}")
                assert reread.status_code == 200 and reread.json() == run
                job_id = job_ids[1]
                fact_response = client.post(
                    "/library/facts",
                    json={
                        "kind": "experience",
                        "group_id": "合成项目",
                        "content": {"summary": "负责接口开发"},
                        "source_type": "manual",
                    },
                )
                assert fact_response.status_code == 201, fact_response.text
                fact = fact_response.json()
                assert client.post(f"/library/facts/{fact['id']}/confirm").status_code == 200
                variant_response = client.post(f"/library/runs/{run['id']}/variants/1", json={})
                assert variant_response.status_code == 201, variant_response.text
                variant = variant_response.json()
                approved_variant = client.post(f"/library/variants/{variant['id']}/approve")
                assert approved_variant.status_code == 200, approved_variant.text
                variant = approved_variant.json()
                kit_payload = {
                    "variant_id": variant["id"],
                    "variant_revision": variant["revision"],
                    "channels": ["greeting"],
                    "mode": "local",
                    "selected_fact_refs": [{"fact_id": fact["id"], "revision": 1}],
                    "operation_id": "continuous-kit",
                }
                kit_response = client.post(f"/library/runs/{run['id']}/kits/1", json=kit_payload)
                assert kit_response.status_code == 201, kit_response.text
                kit = kit_response.json()
                assert (
                    client.post(f"/library/runs/{run['id']}/kits/1", json=kit_payload).json()["id"]
                    == kit["id"]
                )
                assert client.post(f"/library/kits/{kit['id']}/approve").status_code == 200
                operation = client.get("/library/operations/continuous-kit")
                assert operation.status_code == 200 and operation.json()["state"] == "completed"
                attempt_response = client.post(
                    f"/library/applications/{job_id}/attempts",
                    json={
                        "variant_id": variant["id"],
                        "variant_revision": variant["revision"],
                        "kit_id": kit["id"],
                        "channel": "合成渠道",
                    },
                )
                assert attempt_response.status_code == 201, attempt_response.text
                attempt = attempt_response.json()
                for revision, kind, occurred in (
                    (1, "submitted", "2026-12-24T09:00:00+08:00"),
                    (2, "interview", "2026-12-26T09:00:00+08:00"),
                    (3, "replied", "2026-12-25T09:00:00+08:00"),
                ):
                    event = client.post(
                        f"/library/attempts/{attempt['id']}/events",
                        json={"kind": kind, "occurred_at": occurred, "expected_revision": revision},
                    )
                    assert event.status_code == 201, event.text
                timeline = client.get(f"/library/applications/{job_id}/timeline")
                assert (
                    timeline.status_code == 200 and timeline.json()["current_stage"] == "interview"
                )
                reminder_response = client.post(
                    f"/library/attempts/{attempt['id']}/reminders",
                    json={"due_at": "2026-12-28T09:00:00+08:00", "timezone": "Asia/Shanghai"},
                )
                assert reminder_response.status_code == 201
                reminder = reminder_response.json()
                postponed = client.patch(
                    f"/library/reminders/{reminder['id']}",
                    json={
                        "expected_revision": 1,
                        "status": "postponed",
                        "due_at": "2026-12-30T09:00:00+08:00",
                    },
                )
                assert postponed.status_code == 200 and postponed.json()["status"] == "open"
                session_response = client.post(
                    "/library/interview-sessions", json={"attempt_id": attempt["id"]}
                )
                assert session_response.status_code == 201, session_response.text
                session = session_response.json()
                assert session["variant_revision"] == variant["revision"]
                note = client.post(
                    f"/library/jobs/{job_id}/company-notes",
                    json={
                        "title": "合成公司资料",
                        "excerpt": "合成内容",
                        "observed_on": "2026-12-28",
                    },
                )
                assert note.status_code == 201
                sentinel = "CONTINUOUS-SENSITIVE"
                debrief = client.post(
                    f"/library/interview-sessions/{session['id']}/debrief",
                    json={
                        "reflection": "合成复盘",
                        "todos": [],
                        "save_as_answer": {
                            "question": "身份证号",
                            "answer": sentinel,
                            "sensitivity": "sensitive",
                        },
                    },
                )
                assert debrief.status_code == 200 and sentinel not in debrief.text
                stats = client.get(
                    "/library/application-stats?from=2026-01-01&to=2027-01-01&group_by=channel"
                )
                assert stats.status_code == 200 and stats.json()["included"] == 1
                impact = client.get(f"/library/jobs/{job_id}/deletion-impact")
                assert impact.status_code == 200 and impact.json()["attempts"] == 1
                assert model.calls == []
                with socket.socket() as restart_sock:
                    restart_sock.bind(("127.0.0.1", 0))
                    restart_port = restart_sock.getsockname()[1]
                    restarted_app = create_app(
                        replace(services(max_jobs=3), llm=model), library_path=database
                    )
                    restarted_server = uvicorn.Server(
                        uvicorn.Config(restarted_app, access_log=False, log_level="warning")
                    )
                    restarted_thread = Thread(
                        target=restarted_server.run, kwargs={"sockets": [restart_sock]}, daemon=True
                    )
                    restarted_thread.start()
                    try:
                        deadline = monotonic() + 20
                        while not restarted_server.started:
                            if not restarted_thread.is_alive() or monotonic() > deadline:
                                raise RuntimeError("Restarted offline API failed to start")
                            sleep(0.05)
                        with httpx.Client(
                            base_url=f"http://127.0.0.1:{restart_port}", timeout=20, trust_env=False
                        ) as restarted:
                            assert restarted.get(f"/library/runs/{run['id']}").json() == run
                            restored_timeline = restarted.get(
                                f"/library/applications/{job_id}/timeline"
                            )
                            assert restored_timeline.json()["current_stage"] == "interview"
                            restored_sessions = restarted.get(
                                f"/library/interview-sessions?attempt_id={attempt['id']}"
                            )
                            assert len(restored_sessions.json()) == 1
                            assert sentinel not in restored_sessions.text
                    finally:
                        restarted_server.should_exit = True
                        restarted_thread.join(timeout=30)
                        if restarted_thread.is_alive():
                            raise RuntimeError("Restarted offline API did not stop")
                return {
                    "status": "passed",
                    "mode": "injected_services",
                    "port": port,
                    "profiles": 1,
                    "jobs": len(job_ids),
                    "matches": len(run["report"]["match_results"]),
                    "model_calls": len(model.calls),
                    "legacy": legacy,
                    "restart_verified": True,
                    "continuous_steps": 8,
                }
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            if thread.is_alive():
                raise RuntimeError("Temporary offline API did not stop")


def main() -> int:
    results = [run_offline_verification(), run_offline_verification(legacy=True)]
    print(json.dumps(results, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
