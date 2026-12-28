"""Measure local workbench behavior. Only --live sends synthetic data to the configured LLM."""

import argparse
import json
import logging
import math
from pathlib import Path
from statistics import correlation, mean
from tempfile import TemporaryDirectory
from time import perf_counter

from app.business.matching_engine import EvidenceMatchingEngine, MatchingEngine
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobProfile
from eval.evaluators.match_eval import evaluate_matching

DATA = Path(__file__).parent / "datasets"


def dataset(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def ranks(values):
    return [sum(x < v for x in values) + (values.count(v) + 1) / 2 for v in values]


def ranking(cases, engine):
    ndcg, rho = [], []
    for case in cases:
        candidate = CandidateProfile.model_validate(case["candidate"])
        labels = case["relevance"]
        scores = [
            engine.match(
                candidate, JobProfile(job_index=i, title="岗位", required_skills=req)
            ).score
            for i, req in enumerate(case["requirements"])
        ]
        if len(scores) != len(labels) or None in scores or len(set(labels)) < 2:
            raise ValueError("Ranking fixture must have aligned scores and varying labels")

        def dcg(values):
            return sum((2**v - 1) / math.log2(i + 2) for i, v in enumerate(values[:3]))

        # Average gain over tied scores so file order cannot break ties.
        gains = [
            mean(2 ** labels[j] - 1 for j, s in enumerate(scores) if s == v)
            for v in sorted(scores, reverse=True)[:3]
        ]
        ndcg.append(
            sum(g / math.log2(i + 2) for i, g in enumerate(gains))
            / dcg(sorted(labels, reverse=True))
        )
        if len(set(scores)) > 1:
            rho.append(correlation(ranks(scores), ranks(labels)))
    return {
        "groups": len(cases),
        "ndcg_at_3": round(mean(ndcg), 4),
        "spearman": round(mean(rho), 4) if rho else None,
        "defined_spearman": len(rho),
    }


def offline():
    data = dataset("ranking_cases.json")
    cases = dataset("matching_cases.json") + dataset("matching_quality_cases.json")
    return {
        "skills": evaluate_matching(cases, engine=EvidenceMatchingEngine()),
        "ranking_source": data["source"],
        "ranking": {
            version: ranking(data["cases"], engine)
            for version, engine in [("1.1", MatchingEngine()), ("1.3", EvidenceMatchingEngine())]
        },
    }


class Usage(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []
        self.operations = 0

    def emit(self, record):
        if record.msg == "llm.attempt_finished":
            self.records.append(
                (getattr(record, "input_tokens", None), getattr(record, "output_tokens", None))
            )
        if record.msg == "llm.completed":
            self.operations += 1

    def report(self, prices):
        known = all(i is not None and o is not None for i, o in self.records)
        inputs = sum(i for i, _ in self.records) if known else None
        outputs = sum(o for _, o in self.records) if known else None
        return {
            "operations": self.operations,
            "completed_calls": len(self.records),
            "input_tokens": inputs,
            "output_tokens": outputs,
            "estimated_cost_cny": (inputs * prices[0] + outputs * prices[1]) / 1_000_000
            if known and prices
            else None,
        }


def live(prices):
    from fastapi.testclient import TestClient

    from app.api.main import create_app

    results = {}
    usage = Usage()
    logger = logging.getLogger("jobpilot")
    with (
        TemporaryDirectory() as tmp,
        TestClient(create_app(library_path=Path(tmp) / "test.db")) as client,
    ):

        def post(path, body):
            r = client.post("/library/" + path, json=body)
            if not r.is_success:
                raise RuntimeError(f"{path} HTTP {r.status_code} {r.headers.get('x-request-id')}")
            return r.json()

        resume = post(
            "resumes",
            {
                "name": "合成简历",
                "text": (
                    "学历：本科在读\n"
                    "技能：Python、FastAPI\n"
                    "项目：订单系统\n"
                    "使用 Python 和 FastAPI 开发订单查询接口。"
                ),
            },
        )
        jobs = [
            {
                "text": (
                    "后端开发实习生\n"
                    "岗位职责：开发订单查询接口。\n"
                    "任职要求：熟练使用 Python，掌握 FastAPI，熟悉 Redis。"
                )
            },
            {
                "text": (
                    "前端开发实习生\n岗位职责：开发网页。\n任职要求：熟练使用 Vue 和 TypeScript。"
                )
            },
        ]
        ids = [post("jobs", j)["id"] for j in jobs]
        post("materials", {"name": "合成记录", "content": "为订单查询增加 Redis 缓存。"})
        logger.addHandler(usage)

        def measure(label, action):
            usage.records.clear()
            start = perf_counter()
            try:
                values = action()
            except Exception as exc:
                values = {
                    "ok": False,
                    "error": str(exc)
                    if type(exc) is RuntimeError and " HTTP " in str(exc)
                    else type(exc).__name__,
                }
            results[label] = {
                **values,
                "ms": round((perf_counter() - start) * 1000),
                **usage.report(prices),
            }
            print(label, results[label], flush=True)

        def compare():
            saved = post("runs", {"resume_id": resume["id"], "job_ids": ids, "need_advice": False})
            report = saved["report"]
            scores = {m["job_index"]: m["score"] for m in report["match_results"]}
            return {
                "ok": report["status"] == "success"
                and len(scores) == 2
                and None not in scores.values()
                and scores[0] > scores[1],
                "scores": scores,
                "status": report["status"],
            }

        def instant():
            report = post(
                "runs/instant", {"resume_id": resume["id"], "jobs": jobs[:1], "need_advice": False}
            )
            return {
                "ok": report["status"] == "success" and len(report["match_results"]) == 1,
                "pros_cons": len(report["pros_cons"]),
                "status": report["status"],
            }

        def search():
            result = post("materials/search", {"skill": "Redis"})
            return {
                "ok": bool(result["hits"] and result["reranked"]),
                "reranked": result["reranked"],
            }

        try:
            measure("first_pair", compare)
            measure("repeat_pair", compare)
            measure("instant", instant)
            measure(
                "definition",
                lambda: {
                    "ok": bool(
                        post("skills/explain", {"items": [{"skill": "Redis"}]})["definitions"][0]
                    )
                },
            )
            measure("local_search", search)
        finally:
            logger.removeHandler(usage)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--prices", nargs=2, type=float, metavar=("INPUT", "OUTPUT"), help="CNY per million tokens"
    )
    parser.add_argument("--output", type=Path, default=Path("log/workbench-eval.json"))
    args = parser.parse_args()
    report = offline()
    if args.live:
        report["live"] = live(args.prices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report))
    return int(
        bool(report["skills"]["failures"])
        or any(not r["ok"] for r in report.get("live", {}).values())
    )


if __name__ == "__main__":
    raise SystemExit(main())
