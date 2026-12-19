"""Source-link pass-through and per-job gap coverage (Phase 2 of the upgrade)."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.agents.jd_analyzer import JDAnalyzer
from app.api.main import create_app
from app.schemas.common import EvidenceRef
from app.schemas.gap import SkillGap
from app.schemas.input import AgentInput, InternalInput
from app.schemas.job import JobProfile
from app.schemas.match import MatchResult
from app.schemas.report import FinalReport
from tests.test_api import services
from tests.test_multi_jd import CountingRetrieverStub
from tests.test_workflow import CountingResumeParser, StaticJDAnalyzer, dependencies, invoke

LINKS = ["https://example.com/jobs/1", "https://example.com/jobs/2"]


def test_source_links_are_attached_to_the_matching_job():
    result = invoke(
        dependencies(CountingResumeParser(), StaticJDAnalyzer(), retriever=CountingRetrieverStub()),
        ["Python,Docker", "Python,SQL"],
        sources=LINKS,
    )
    report = result["final_report"]

    by_index = {job.job_index: job for job in report.job_profiles}
    assert by_index[0].source_url == LINKS[0]
    assert by_index[1].source_url == LINKS[1]


def test_jobs_without_a_supplied_link_stay_empty():
    result = invoke(
        dependencies(CountingResumeParser(), StaticJDAnalyzer(), retriever=CountingRetrieverStub()),
        ["Python,Docker", "Python,SQL"],
        sources=[LINKS[1], None],
    )
    by_index = {job.job_index: job for job in result["final_report"].job_profiles}

    assert by_index[0].source_url == LINKS[1]
    assert by_index[1].source_url is None


def test_omitting_the_whole_source_list_leaves_every_link_empty():
    result = invoke(
        dependencies(CountingResumeParser(), StaticJDAnalyzer(), retriever=CountingRetrieverStub()),
        ["Python,Docker"],
    )
    assert result["final_report"].job_profiles[0].source_url is None


def test_a_source_list_that_cannot_be_aligned_by_position_is_rejected():
    with pytest.raises(ValidationError, match="aligned"):
        AgentInput(resume_text="Python", raw_jobs=["a", "b"], job_sources=[LINKS[0]])

    with pytest.raises(ValidationError, match="aligned"):
        InternalInput(resume_text="Python", raw_jobs=["a", "b"], job_sources=[LINKS[0]])


@pytest.mark.parametrize(
    "link",
    ["ftp://example.com/job", "example.com/job", "javascript:alert(1)"],
)
def test_a_source_that_is_not_an_absolute_http_link_is_rejected(link):
    with pytest.raises(ValidationError):
        AgentInput(resume_text="Python", raw_jobs=["a"], job_sources=[link])


def test_the_extractor_cannot_supply_or_keep_a_source_url():
    """A URL invented during extraction would be indistinguishable from a real one."""

    class UrlInventingLLM:
        def structured(self, schema, **kwargs):
            return JobProfile(
                job_index=0,
                title="Engineer",
                source_url="https://invented.example/job",
                required_skills=["Python"],
                evidence=[
                    EvidenceRef(
                        source_id="job:0",
                        quote="Required skills: Python",
                        locator="line:1",
                    )
                ],
            )

    profile = JDAnalyzer(UrlInventingLLM()).analyze(
        "Title: Engineer\nRequired skills: Python",
        job_index=0,
        source_id="job:0",
    )

    # The invented URL is neither required to appear in the JD text (which would
    # have failed grounding) nor kept in the result.
    assert profile.source_url is None
    assert profile.required_skills == ["Python"]


def test_every_parsed_job_gets_its_own_gap_list():
    result = invoke(
        dependencies(CountingResumeParser(), StaticJDAnalyzer(), retriever=CountingRetrieverStub()),
        ["Python,Docker", "Python,SQL", "Python"],
        selected=1,
    )
    report = result["final_report"]

    assert sorted(report.job_gaps) == [0, 1, 2]
    assert [gap.skill for gap in report.job_gaps[0]] == ["Docker"]
    assert [gap.skill for gap in report.job_gaps[1]] == ["SQL"]
    assert report.job_gaps[2] == []
    # The selected slice still drives the existing plan/retrieval consumers.
    assert report.skill_gaps == report.job_gaps[1]


def test_a_failed_job_contributes_no_gap_list():
    result = invoke(
        dependencies(
            CountingResumeParser(),
            StaticJDAnalyzer(failures={1}),
            retriever=CountingRetrieverStub(),
        ),
        ["Python,Docker", "broken"],
        selected=0,
    )
    report = result["final_report"]

    assert sorted(report.job_gaps) == [0]
    assert report.status == "partial"


def test_agent_run_carries_posting_links_to_the_report():
    client = TestClient(create_app(services(max_jobs=20)))
    response = client.post(
        "/agent/run",
        json={
            "resume_text": "Python",
            "raw_jobs": ["Python,Docker", "Python,SQL"],
            "job_sources": [LINKS[0], None],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["job_profiles"][0]["source_url"] == LINKS[0]
    assert body["job_profiles"][1]["source_url"] is None


def test_agent_run_rejects_a_misaligned_link_list():
    client = TestClient(create_app(services(max_jobs=20)))
    response = client.post(
        "/agent/run",
        json={
            "resume_text": "Python",
            "raw_jobs": ["Python", "SQL"],
            "job_sources": [LINKS[0]],
        },
    )

    assert response.status_code == 422


def test_batch_endpoint_carries_posting_links_to_the_report():
    client = TestClient(create_app(services(max_jobs=20)))
    response = client.post(
        "/jobs/batch",
        json={
            "candidate_profile": {"skills": ["Python"]},
            "raw_jobs": ["Python,Docker"],
            "job_sources": [LINKS[0]],
        },
    )

    assert response.status_code == 200
    assert response.json()["job_profiles"][0]["source_url"] == LINKS[0]


def _match(*, matched, missing) -> MatchResult:
    return MatchResult(
        job_index=0,
        matched_required_skills=matched,
        missing_required_skills=missing,
        required_skill_coverage=len(matched) / (len(matched) + len(missing)),
        preferred_skill_coverage=0.0,
        project_similarity=0.0,
        project_similarity_available=False,
    )


def _gap(skill: str) -> SkillGap:
    return SkillGap(
        skill=skill,
        requirement_type="required",
        reason="Not mentioned",
        evidence_status="not_mentioned",
        jd_evidence=[EvidenceRef(source_id="jd:0", quote=f"{skill} required", locator="line:2")],
        priority=1,
    )


def _report(**overrides) -> FinalReport:
    payload = {
        "request_id": "phase2",
        "status": "partial",
        "job_profiles": [
            JobProfile(
                job_index=0,
                title="Engineer",
                required_skills=["Python", "Docker"],
                evidence=[EvidenceRef(source_id="jd:0", quote="Python, Docker", locator="line:1")],
            )
        ],
        "match_results": [_match(matched=["Python"], missing=["Docker"])],
        "job_gaps": {0: [_gap("Docker")]},
    }
    payload.update(overrides)
    return FinalReport(**payload)


def test_report_accepts_gaps_that_come_from_that_jobs_missing_skills():
    report = _report()
    assert [gap.skill for gap in report.job_gaps[0]] == ["Docker"]


def test_report_rejects_gaps_for_a_job_that_was_not_parsed():
    with pytest.raises(ValidationError, match="unknown job"):
        _report(job_gaps={0: [_gap("Docker")], 5: [_gap("Docker")]})


def test_report_rejects_a_gap_that_the_match_did_not_report_as_missing():
    with pytest.raises(ValidationError, match="missing skills"):
        _report(job_gaps={0: [_gap("Kubernetes")]})
