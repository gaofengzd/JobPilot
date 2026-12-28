import json

import pytest

from app.business.education import compare_education
from app.business.workbench import compare_conditions
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobProfile
from app.schemas.workbench import Preferences
from app.utils.resume_files import ResumeDocument
from eval.blind_eval import (
    build_dataset,
    evaluate,
    final_labels,
    generate,
    metrics,
    read_csv,
    read_labels,
    review_rows,
    write_csv,
)


def test_frozen_packet_has_thirty_source_isolated_groups_and_blank_labels(tmp_path):
    dataset = tmp_path / "dataset.json"
    packet = tmp_path / "packet"
    generate(dataset, packet)
    data = json.loads(dataset.read_text(encoding="utf-8"))
    assert len(data["cases"]) == 30
    assert {case["profession"] for case in data["cases"]} == {"后端开发", "前端开发", "数据分析"}
    assert all(len(case["jobs"]) == 3 for case in data["cases"])
    assert sum(case["split"] == "dev" for case in data["cases"]) == 18
    assert sum(case["split"] == "holdout" for case in data["cases"]) == 12
    assert len({case["resume_family_id"] for case in data["cases"]}) == 15
    for family in data["families"]:
        splits = {
            case["split"]
            for case in data["cases"]
            if case["resume_family_id"] == family["resume_family_id"]
        }
        assert len(splits) == 1
    for case in data["cases"]:
        CandidateProfile.model_validate(case["candidate"])
        Preferences.model_validate(case["preferences"])
        for job in case["jobs"]:
            JobProfile.model_validate(job["profile"])
    assert (
        sum(
            job["scenario"] == "info_insufficient" for case in data["cases"] for job in case["jobs"]
        )
        == 6
    )
    rows_a = read_csv(packet / "annotator_a.csv")
    rows_b = read_csv(packet / "annotator_b.csv")
    assert len(rows_a) == len(rows_b) == 90
    assert [(row["case_id"], row["job_id"]) for row in rows_a] != [
        (row["case_id"], row["job_id"]) for row in rows_b
    ]
    assert {(row["case_id"], row["job_id"]) for row in rows_a} == {
        (row["case_id"], row["job_id"]) for row in rows_b
    }
    for row in rows_a + rows_b:
        assert row["relevance_0_to_3"] == ""
        assert row["rank_1_best_to_3"] == ""
        assert row["hard_conflict_yes_no_unclear"] == ""
        assert row["insufficient_info_yes_no"] == ""
        assert "scenario" not in row and "split" not in row and "score" not in row
    assert generate(dataset, packet, check=True)["status"] == "passed"


def test_annotations_require_two_declared_people(tmp_path):
    data = build_dataset()
    generate(tmp_path / "dataset.json", tmp_path / "packet")
    with pytest.raises(ValueError, match="independent human declaration"):
        read_labels(data, tmp_path / "packet")


def test_disagreement_needs_review_before_final_labels(tmp_path):
    data = build_dataset()
    labels = {}
    for case in data["cases"]:
        for index, job in enumerate(case["jobs"]):
            for annotator in ("a", "b"):
                labels[(annotator, case["case_id"], job["job_id"])] = {
                    "relevance": 3 - index,
                    "rank": index + 1,
                    "hard_conflict": "no",
                    "insufficient_info": "no",
                    "rationale": "temporary unit-test label",
                }
    first = data["cases"][0]["jobs"][0]
    labels[("b", data["cases"][0]["case_id"], first["job_id"])]["relevance"] = 1
    rows = review_rows(data, labels, tmp_path)
    assert len(rows) == 1
    with pytest.raises(ValueError, match="review incomplete"):
        final_labels(data, labels, rows)
    rows[0].update(
        {
            "final_relevance": "3",
            "final_rank": "1",
            "final_hard_conflict": "no",
            "final_insufficient_info": "no",
            "reviewer_ref": "a+b",
            "reviewed_at": "2026-12-28T21:00:00+08:00",
            "resolution_note": "核对临时单元测试原文",
        }
    )
    final = final_labels(data, labels, rows)
    assert final[(data["cases"][0]["case_id"], first["job_id"])]["relevance"] == 3


def test_explicit_conflicts_are_machine_checkable_without_models():
    checked = 0
    for case in build_dataset()["cases"]:
        for job in case["jobs"]:
            if not job["scenario"].endswith("_conflict"):
                continue
            if job["scenario"] == "education_conflict":
                document = ResumeDocument(
                    source_id="resume:test",
                    text=case["resume_text"],
                    lines=tuple(
                        (f"line:{index}", line)
                        for index, line in enumerate(case["resume_text"].splitlines(), 1)
                    ),
                )
                conditions = [
                    compare_education(
                        job["profile"]["education_requirement"],
                        job["text"],
                        CandidateProfile.model_validate(case["candidate"]),
                        document,
                        0,
                    )
                ]
            else:
                conditions = compare_conditions(
                    job["text"], Preferences.model_validate(case["preferences"]), 0
                )
            assert any(condition and condition.status == "conflict" for condition in conditions)
            checked += 1
    assert checked == 15


def test_metrics_keep_effective_denominators_and_conflict_misses():
    data = build_dataset()
    data["cases"] = data["cases"][:2]
    labels, predictions = {}, {}
    for case_index, case in enumerate(data["cases"]):
        for index, job in enumerate(case["jobs"]):
            key = (case["case_id"], job["job_id"])
            labels[key] = {
                "relevance": 3 - index,
                "rank": index + 1,
                "hard_conflict": "yes" if case_index == 0 and index == 0 else "no",
                "insufficient_info": "yes" if index == 2 else "no",
            }
            scores_13 = [0.9, 0.8, 0.1] if case_index == 0 else [0.9, 0.8, 0.1]
            scores_11 = [0.9, 0.8, 0.1] if case_index == 0 else [0.8, 0.9, 0.1]
            predictions[key] = {
                "scores": {"1.1": scores_11[index], "1.3": scores_13[index]},
                "hard_conflict": False,
                "conditions": [],
            }
    report = metrics(
        data,
        labels,
        {"relevance": 1.0},
        {"a": {"person_ref": "test-a"}, "b": {"person_ref": "test-b"}},
        predictions,
    )
    assert report["ranking"]["1.3"]["all"]["ndcg_at_3"] == 1.0
    assert report["ranking"]["1.3"]["all"]["ndcg_denominator"] == 2
    assert report["ranking"]["1.3"]["all"]["spearman_denominator"] == 2
    assert report["hard_conflict"]["fn"] == 1
    assert report["hard_conflict"]["miss_rate"] == 1.0
    assert report["hard_conflict"]["effective_denominator"] == 6
    assert report["information_insufficiency"] == {"yes": 2, "score_defined": 2}
    assert report["ranking_volatility_1_1_vs_1_3"]["top1_changed"] == 1
    assert report["ranking_volatility_1_1_vs_1_3"]["pairwise_inversions"] == 1


def test_check_requires_existing_frozen_files(tmp_path):
    with pytest.raises(FileNotFoundError):
        generate(tmp_path / "missing.json", tmp_path / "packet", check=True)


def test_evaluation_pipeline_with_temporary_synthetic_labels(tmp_path):
    dataset = tmp_path / "dataset.json"
    packet = tmp_path / "packet"
    generate(dataset, packet)
    for annotator in ("a", "b"):
        path = packet / f"annotator_{annotator}.csv"
        rows = read_csv(path)
        for row in rows:
            rank = int(row["job_id"].rsplit("-", 1)[1])
            row["relevance_0_to_3"] = str(4 - rank)
            row["rank_1_best_to_3"] = str(rank)
            row["hard_conflict_yes_no_unclear"] = "no"
            row["insufficient_info_yes_no"] = "no"
            row["rationale"] = "temporary unit-test label"
        if annotator == "b":
            rows[0]["relevance_0_to_3"] = "0"
        write_csv(path, list(rows[0]), rows)
        (packet / f"annotator_{annotator}.json").write_text(
            json.dumps(
                {
                    "person_ref": f"test-{annotator}",
                    "completed_at": "2026-12-28T21:00:00+08:00",
                    "independent_declaration": True,
                    "used_model_assistance": False,
                }
            ),
            encoding="utf-8",
        )
    data = json.loads(dataset.read_text(encoding="utf-8"))
    labels, _, _ = read_labels(data, packet)
    reviews = review_rows(data, labels, packet)
    assert len(reviews) == 1
    for row in reviews:
        row.update(
            {
                "final_relevance": row["a_relevance"],
                "final_rank": row["a_rank"],
                "final_hard_conflict": row["a_hard_conflict"],
                "final_insufficient_info": row["a_insufficient_info"],
                "reviewer_ref": "test-a+test-b",
                "reviewed_at": "2026-12-28T21:01:00+08:00",
                "resolution_note": "temporary unit-test review",
            }
        )
    write_csv(packet / "review.csv", list(reviews[0]), reviews)

    def scorer(data):
        return {
            (case["case_id"], job["job_id"]): {
                "scores": {
                    "1.1": 3 - job["profile"]["job_index"],
                    "1.3": 3 - job["profile"]["job_index"],
                },
                "hard_conflict": False,
                "conditions": [],
            }
            for case in data["cases"]
            for job in case["jobs"]
        }

    report = evaluate(dataset, packet, scorer=scorer)
    assert report["status"] == "completed"
    assert report["jobs"] == 90
    assert report["label_agreement"]["relevance"] == 0.9889
    assert (packet / "metrics.json").is_file()
    assert (packet / "predictions.json").is_file()
    assert report["audit"]["review_csv_sha256"]
    manifest = json.loads((packet / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["annotation_status"] == "completed"
    assert manifest["metrics_sha256"]
