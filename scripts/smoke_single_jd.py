"""Real-path smoke check: send a single JD and show why a plan may be empty.

The detail page asks for one posting's learning plan, and reflection can degrade
that run to ``partial``.  This script prints the report's ``errors`` so the reason
is visible instead of a silently empty section.

    uv run --locked python scripts/smoke_single_jd.py
"""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).parents[1]
API = "http://127.0.0.1:8000"


def main() -> int:
    payload = {
        "resume_text": (ROOT / "docs" / "简历描述.txt").read_text(encoding="utf-8"),
        "raw_jobs": [
            (ROOT / "data" / "sample_jobs" / "ai-agent-engineer.txt").read_text(encoding="utf-8")
        ],
        "job_sources": ["https://example.com/jobs/2"],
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
    print("status", report.get("status"))
    print("errors", json.dumps(report.get("errors"), ensure_ascii=False, indent=2))
    print("warnings", json.dumps(report.get("warnings"), ensure_ascii=False, indent=2))
    print("gaps", [gap["skill"] for gap in report.get("skill_gaps", [])])
    plan = report.get("learning_plan") or {}
    tasks = [(task["skill"], task["source_chunk_ids"]) for task in plan.get("tasks", [])]
    print("plan tasks", tasks)
    print("suggestions", len(report.get("resume_suggestions", [])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
