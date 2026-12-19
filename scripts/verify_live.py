"""Explicit live API acceptance using only public synthetic fixtures.

Calls the configured provider and local BGE; produces real evidence, not mocks.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path
from time import perf_counter

import httpx

from app.schemas.report import FinalReport


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = root / "eval/reports/v1.1-live"
    output.mkdir(parents=True, exist_ok=True)
    resume = (root / "data/sample_resumes/candidate_backend.md").read_text(encoding="utf-8")
    filenames = [
        "backend-python",
        "ai-agent-engineer",
        "data-engineer",
        "qa-automation",
        "devops-platform",
    ]
    jobs = [
        (root / f"data/sample_jobs/{name}.txt").read_text(encoding="utf-8") for name in filenames
    ]
    cases = [
        ("text-single", {"resume_text": resume, "raw_jobs": jobs[:1], "need_advice": False}, None),
        (
            "pdf-single",
            {"raw_jobs": jobs[:1], "need_advice": False},
            root / "data/sample_resumes/candidate_agent.pdf",
        ),
        ("batch-five", {"resume_text": resume, "raw_jobs": jobs, "need_advice": True}, None),
        (
            "detail-second",
            {"resume_text": resume, "raw_jobs": jobs[1:2], "need_advice": True},
            None,
        ),
        (
            "uncovered-skill",
            {
                "resume_text": resume,
                "raw_jobs": [
                    (
                        "Title: Craft Intern\nRequired skills: Python\n"
                        "Preferred skills: BasketWeavingXYZ\nResponsibilities: Build Python APIs."
                    )
                ],
                "need_advice": True,
            },
            None,
        ),
    ]
    results = []
    with httpx.Client(timeout=1800, trust_env=False) as client:
        for name, payload, file in cases:
            started = perf_counter()
            try:
                if file:
                    response = client.post(
                        args.api + "/agent/run-file",
                        data={"payload": json.dumps(payload)},
                        files={"file": (file.name, file.read_bytes(), "application/pdf")},
                    )
                else:
                    response = client.post(args.api + "/agent/run", json=payload)
                data = response.json()
                (output / f"{name}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                report = (
                    FinalReport.model_validate_json(response.content)
                    if response.status_code == 200
                    else None
                )
                ok = (
                    report is not None
                    and report.status == "success"
                    and len(report.job_profiles) == len(payload["raw_jobs"])
                )
                if name == "uncovered-skill" and report:
                    ok = (
                        ok
                        and all(
                            t.skill != "BasketWeavingXYZ"
                            for t in (report.learning_plan.tasks if report.learning_plan else [])
                        )
                        and any(g.skill == "BasketWeavingXYZ" for g in report.skill_gaps)
                    )
                result = {
                    "case": name,
                    "ok": ok,
                    "http_status": response.status_code,
                    "status": report.status if report else "error",
                    "request_id": report.request_id
                    if report
                    else response.headers.get("X-Request-ID"),
                    "duration_seconds": round(perf_counter() - started, 2),
                    "errors": report.errors if report else [str(data.get("detail"))],
                }
            except Exception as exc:
                result = {
                    "case": name,
                    "ok": False,
                    "error_type": type(exc).__name__,
                    "duration_seconds": round(perf_counter() - started, 2),
                }
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
            (output / "summary.json").write_text(
                json.dumps(
                    {
                        "mode": "live",
                        "version": "1.1.0",
                        "timestamp": datetime.now().astimezone().isoformat(),
                        "results": results,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
