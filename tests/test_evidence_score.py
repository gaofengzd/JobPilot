import json
from pathlib import Path

from app.business.matching_engine import EvidenceMatchingEngine
from app.schemas.candidate import CandidateProfile, Project
from app.schemas.job import JobProfile


class Vectors:
    model_id = "stub"

    def embed_documents(self, texts):
        assert len(texts) == 3
        return [[1, 0], [1, 0], [0, 1]]


def test_one_good_duty_does_not_hide_another():
    engine = EvidenceMatchingEngine(Vectors())
    profile = CandidateProfile(projects=[Project(name="ABC", description="ABC")])
    job = JobProfile(job_index=0, title="dev", responsibilities=["yes", "no"])
    result = engine.match(profile, job)
    assert result.project_similarity == 0.5 and result.score == 50
    assert result.information_level == "有限"
    assert engine.match(CandidateProfile(), job).score is None


def test_evidence_ranking():
    data = json.loads(Path("eval/datasets/ranking_cases.json").read_text(encoding="utf-8"))
    engine = EvidenceMatchingEngine(Vectors())
    for case in data["cases"]:
        candidate = CandidateProfile.model_validate(case["candidate"])
        results = [
            engine.match(candidate, JobProfile(job_index=i, title="dev", required_skills=req))
            for i, req in enumerate(case["requirements"])
        ]
        assert [
            case["relevance"][r.job_index] for r in sorted(results, key=lambda x: -x.score)
        ] == [3, 2, 1, 0]
        assert all(r.score_version == "1.3" for r in results)
