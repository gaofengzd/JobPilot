import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agents.resume_parser import ResumeParser
from app.api.main import create_app
from app.business.education import compare_education
from app.business.matching_engine import MatchingEngine
from app.schemas.candidate import CandidateProfile, Education
from app.schemas.common import EvidenceRef
from app.schemas.job import JobProfile
from app.utils.resume_files import load_resume_bytes
from tests.test_api import services

CASES = Path(__file__).resolve().parents[1] / "eval/datasets/education_cases.json"


class OmitEducation:
    def structured(self, schema, **options):
        return CandidateProfile()


@pytest.mark.parametrize(
    "case", json.loads(CASES.read_text(encoding="utf-8")), ids=lambda case: case["id"]
)
def test_education_cases(case):
    document = load_resume_bytes("sample.txt", case["resume"].encode())
    candidate = ResumeParser(OmitEducation()).parse_document(document)
    result = compare_education(None, case["jd"], candidate, document, 1)
    if case["status"] is None:
        assert result is None
        assert candidate.education == []
        return
    assert result.key == "education"
    assert result.status == case["status"]
    assert result.evidence.quote == case["expected_requirement"]
    assert result.evidence.source_id == "job:1"
    if case.get("resume_evidence"):
        assert any(ref.source_id == document.source_id for ref in result.additional_evidence)


def test_missed_enrollment_is_recovered_for_an_existing_degree():
    class OnlyDegree:
        def structured(self, schema, **options):
            return CandidateProfile(
                education=[Education(degree="硕士")],
                evidence=[dict(source_id="resume:text", quote="硕士", locator="line:1")],
            )

    candidate = ResumeParser(OnlyDegree()).parse_text("教育经历\n示例大学 硕士研究生 至今")
    assert len(candidate.education) == 1
    assert candidate.education[0].degree == "硕士"
    assert candidate.education[0].end_date == "至今"


def test_saved_analysis_keeps_education_evidence_without_personal_preferences(tmp_path):
    library = tmp_path / "library.sqlite3"
    dependencies = services(resume_parser=ResumeParser(OmitEducation()))
    with TestClient(create_app(dependencies, library_path=library)) as client:
        resume = client.post(
            "/library/resumes", json={"name": "Example", "text": "教育经历\n硕士研究生 至今"}
        ).json()
        job = client.post("/library/jobs", json={"text": "本科/硕士在读"}).json()
        response = client.post(
            "/library/runs", json={"resume_id": resume["id"], "job_ids": [job["id"]]}
        )
        assert response.status_code == 201
        result = response.json()
        (check,) = result["conditions"]["0"]
        assert (check["key"], check["status"], check["evidence"]["quote"]) == (
            "education",
            "fit",
            "本科/硕士在读",
        )
        assert check["additional_evidence"][0]["quote"] == "硕士研究生 至今"
    with TestClient(create_app(dependencies, library_path=library)) as reopened:
        assert reopened.get(f"/library/runs/{result['id']}").json() == result


def test_resume_skill_section_and_coursework_supply_different_levels_of_evidence():
    candidate = ResumeParser(OmitEducation()).parse_text(
        "教育经历\n本科 至今\n主修课程：机器学习、算法设计\n"
        "专业技能\n熟悉主流大模型 API 调用，计划学习机器学习工程"
        "\n项目经历\n希望之后掌握智能体开发"
    )
    assert candidate.skills == ["大模型"]
    basic = EvidenceRef(
        source_id="job:0", quote="具备技术理解力：了解机器学习基本概念", locator="line:2"
    )
    practical = EvidenceRef(source_id="job:0", quote="必须具备机器学习项目经验", locator="line:3")
    job = JobProfile(job_index=0, title="实习岗位", required_skills=["大模型", "机器学习"])
    engine = MatchingEngine()
    result = engine.match(candidate, job.model_copy(update={"evidence": [basic]}))
    assert result.matched_required_skills == ["大模型", "机器学习"]
    assert any("主修课程" in proof for proof in result.evidence)
    advanced = engine.match(candidate, job.model_copy(update={"evidence": [basic, practical]}))
    assert advanced.missing_required_skills == ["机器学习"]
