"""Exercise the Docker image with synthetic data and no external model calls."""

import argparse
import hashlib
import json
import shutil
import socket
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.services.embedding import DEFAULT_EMBEDDING_MODEL_PATH
from tests.test_api import services

ROOT = Path(__file__).resolve().parents[1]


def docker(*args: str) -> str:
    result = subprocess.run(
        ["docker", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    return result.stdout.strip()


def call(client, method: str, path: str, expected: int = 200, **kwargs):
    response = client.request(method, path, **kwargs)
    if response.status_code != expected:
        raise RuntimeError(
            f"{method} {path}: HTTP {response.status_code}, "
            f"request_id={response.headers.get('x-request-id')}"
        )
    return response


def seed_history(database: Path) -> dict[str, str]:
    with TestClient(create_app(services(max_jobs=2), library_path=database)) as client:
        resume = call(
            client,
            "POST",
            "/library/resumes?activate=true",
            expected=201,
            json={"name": "容器合成简历", "text": "Skills: Python"},
        ).json()
        job = call(
            client,
            "POST",
            "/library/jobs",
            expected=201,
            json={"text": "Python,Docker", "title": "合成后端岗位"},
        ).json()
        run = call(
            client,
            "POST",
            "/library/runs",
            expected=201,
            json={"resume_id": resume["id"], "job_ids": [job["id"]], "need_advice": False},
        ).json()
        variant = call(
            client, "POST", f"/library/runs/{run['id']}/variants/0", expected=201, json={}
        ).json()
        variant = call(client, "POST", f"/library/variants/{variant['id']}/approve").json()
        call(
            client,
            "POST",
            "/library/materials",
            expected=201,
            json={"name": "容器合成材料", "content": "使用 Redis 为订单接口增加缓存。"},
        )
    return {
        "resume_id": resume["id"],
        "job_id": job["id"],
        "run_id": run["id"],
        "variant_id": variant["id"],
    }


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_container(name: str, image: str, database: Path, models: Path | None) -> int:
    port = free_port()
    command = [
        "run",
        "--detach",
        "--name",
        name,
        "--env",
        "LLM_MODEL=offline-not-used",
        "--env",
        "LLM_API_KEY=offline-not-used",
        "--env",
        "LLM_BASE_URL=http://127.0.0.1:9",
        "--env",
        "HF_HUB_OFFLINE=1",
        "--env",
        "TRANSFORMERS_OFFLINE=1",
        "--env",
        "EMBEDDING_MODEL_PATH=/models/bge-large-zh-v1.5",
        "--env",
        "RERANKER_MODEL_PATH=/models/bge-reranker-v2-m3",
        "--env",
        "JOBPILOT_LIBRARY_PATH=/app/data/private/check.sqlite3",
        "--mount",
        f"type=bind,source={database.parent.resolve().as_posix()},target=/app/data/private",
        "--publish",
        f"127.0.0.1:{port}:8000",
    ]
    if models is not None:
        command.extend(
            [
                "--mount",
                f"type=bind,source={models.resolve().as_posix()},target=/models,readonly",
            ]
        )
    command.append(image)
    docker(*command)
    return port


def wait_ready(name: str, port: int) -> None:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/health", timeout=2, trust_env=False)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        sleep(0.5)
    raise RuntimeError(f"Container did not become ready: {docker('logs', '--tail', '60', name)}")


def inspect(name: str) -> dict:
    return json.loads(docker("inspect", name))[0]


def history_and_export(client: httpx.Client, identities: dict[str, str]) -> dict[str, object]:
    run = call(client, "GET", f"/library/runs/{identities['run_id']}").json()
    exported = call(client, "GET", f"/library/variants/{identities['variant_id']}/export?fmt=md")
    assert exported.text == "## 技能\n- Python\n"
    return {
        "history_status": run["status"],
        "match_count": len(run["report"]["match_results"]),
        "export_bytes": len(exported.content),
        "export_sha256": hashlib.sha256(exported.content).hexdigest(),
    }


def stop_and_save_logs(name: str, destination: Path) -> None:
    try:
        destination.write_text(docker("logs", name), encoding="utf-8")
    finally:
        docker("rm", "--force", name)


def verify(image: str, models: Path, output: Path) -> dict:
    if not (models / "bge-large-zh-v1.5" / "config.json").is_file():
        raise FileNotFoundError("Synthetic container verification needs local BGE weights")
    if not (models / "bge-reranker-v2-m3" / "config.json").is_file():
        raise FileNotFoundError("Synthetic container verification needs local reranker weights")
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "status": "running",
        "image": image,
        "image_id": docker("image", "inspect", "--format", "{{.Id}}", image),
        "seed_mode": "injected_services",
        "external_model_calls": 0,
    }
    with TemporaryDirectory(prefix="docker-acceptance-", dir=output.parent) as tmp:
        database = Path(tmp) / "main" / "check.sqlite3"
        database.parent.mkdir()
        identities = seed_history(database)
        name = "jobpilot-container-" + uuid4().hex[:12]
        port = start_container(name, image, database, models)
        try:
            wait_ready(name, port)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=300, trust_env=False
            ) as client:
                assert 'id="app"' in call(client, "GET", "/").text
                initial = history_and_export(client, identities)
                search = call(
                    client,
                    "POST",
                    "/library/materials/search",
                    json={"skill": "Redis"},
                ).json()
                assert search["hits"] and search["reranked"]
                call(
                    client,
                    "PATCH",
                    f"/library/jobs/{identities['job_id']}",
                    json={"interest": "interested", "note": "container-restart-sentinel"},
                )
                state = inspect(name)
                assert state["Config"]["User"] == "jobpilot"
                deadline = monotonic() + 90
                while state["State"]["Health"]["Status"] != "healthy" and monotonic() < deadline:
                    sleep(2)
                    state = inspect(name)
                assert state["State"]["Health"]["Status"] == "healthy"
            docker("stop", name)
            docker("start", name)
            wait_ready(name, port)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False
            ) as client:
                restored = history_and_export(client, identities)
                job = call(client, "GET", "/library/jobs").json()[0]
                assert job["note"] == "container-restart-sentinel"
                assert restored == initial
            report["main"] = {
                **initial,
                "health": "healthy",
                "web_http_status": 200,
                "user": "jobpilot",
                "search_hits": len(search["hits"]),
                "reranked": search["reranked"],
                "restart_verified": True,
            }
        finally:
            stop_and_save_logs(name, output.parent / f"{output.stem}-main.log")

        degraded_database = Path(tmp) / "degraded" / "check.sqlite3"
        degraded_database.parent.mkdir()
        shutil.copy2(database, degraded_database)
        name = "jobpilot-degraded-" + uuid4().hex[:12]
        port = start_container(name, image, degraded_database, None)
        try:
            wait_ready(name, port)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False
            ) as client:
                history = history_and_export(client, identities)
                failure = call(
                    client,
                    "POST",
                    "/library/materials/search",
                    expected=500,
                    json={"skill": "Redis"},
                ).json()
                assert failure["detail"]["code"] == "MatchCalculationError"
            report["degraded"] = {
                **history,
                "model_mount": False,
                "retrieval_http_status": 500,
                "retrieval_error": failure["detail"]["code"],
                "local_history_and_export": True,
            }
        finally:
            stop_and_save_logs(name, output.parent / f"{output.stem}-degraded.log")
    report["status"] = "passed"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="jobpilot:1.1-external")
    parser.add_argument("--models", type=Path, default=DEFAULT_EMBEDDING_MODEL_PATH.parent)
    parser.add_argument("--output", type=Path, default=ROOT / "log/docker-acceptance.json")
    args = parser.parse_args()
    try:
        report = verify(args.image, args.models, args.output)
    except Exception as exc:
        report = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc)}
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
