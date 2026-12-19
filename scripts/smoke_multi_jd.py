"""Real-path smoke check: send two JDs to a running local API.

Unit tests never exercise the real wiring (model schema, LLM extraction, retrieval),
so this script posts the repo's own fixtures to ``/agent/run`` and prints what the
browser would see.  Run it after starting the API:

    uv run --locked uvicorn app.api.main:app --host 127.0.0.1 --port 8000
    uv run --locked python scripts/smoke_multi_jd.py
"""

import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).parents[1]
API = "http://127.0.0.1:8000"


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def main() -> int:
    payload = {
        "resume_text": read("docs/简历描述.txt"),
        "raw_jobs": [read("docs/岗位jd.txt"), read("data/sample_jobs/ai-agent-engineer.txt")],
        "job_sources": ["https://example.com/jobs/1", None],
        "selected_job_index": 0,
        "need_advice": True,
    }
    with httpx.Client(timeout=600, trust_env=False) as client:
        response = client.post(f"{API}/agent/run", json=payload)
    print("status_code", response.status_code)
    if response.status_code != 200:
        print(response.text[:2000])
        return 1

    report = response.json()
    print("status", report["status"], "| selected", report["selected_job_index"])
    for job in report["job_profiles"]:
        print(
            f"job {job['job_index']} | {job.get('title')} | {job.get('company')}"
            f" | source {job.get('source_url')}"
        )
    print("scores", [(item["job_index"], item["score"]) for item in report["match_results"]])
    gaps = {index: [gap["skill"] for gap in items] for index, items in report["job_gaps"].items()}
    print("job_gaps", gaps)
    for item in report.get("pros_cons", []):
        print(f"job {item['job_index']}: {len(item['pros'])} pros / {len(item['cons'])} cons")
        for point in item["pros"][:3]:
            print("   +", point["summary"], "|", point["detail"][:40])
        for point in item["cons"][:3]:
            print("   -", point["summary"], "|", point["detail"][:40])
    plan = report.get("learning_plan") or {}
    print("plan tasks", [task["skill"] for task in plan.get("tasks", [])])
    print("suggestions", len(report.get("resume_suggestions", [])))
    print("warnings", report.get("warnings"))
    print("errors", report.get("errors"))
    print("job_errors", report.get("job_errors"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
