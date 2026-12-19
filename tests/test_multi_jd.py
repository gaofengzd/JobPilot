"""Multi-JD contract and workflow coverage (Phase 1 of the job-hunt upgrade)."""

import pytest
from pydantic import ValidationError

from app.api.contracts import JobBatchRequest
from app.core.config import Settings
from app.schemas.candidate import CandidateProfile
from app.schemas.common import MAX_JOBS_PER_REQUEST
from app.schemas.input import AgentInput, InternalInput
from tests.test_workflow import CountingResumeParser, StaticJDAnalyzer, dependencies, invoke


def test_agent_input_accepts_several_jobs_and_rejects_more_than_the_ceiling():
    accepted = AgentInput(resume_text="Python", raw_jobs=["Python", "SQL", "Docker"])
    assert len(accepted.raw_jobs) == 3

    with pytest.raises(ValidationError):
        AgentInput(resume_text="Python", raw_jobs=["job"] * (MAX_JOBS_PER_REQUEST + 1))

    with pytest.raises(ValidationError):
        InternalInput(resume_text="Python", raw_jobs=[])


def test_batch_request_accepts_several_jobs():
    payload = JobBatchRequest(
        candidate_profile=CandidateProfile(skills=["Python"]),
        raw_jobs=["Python,Docker", "SQL"],
    )
    assert len(payload.raw_jobs) == 2


def test_settings_allow_more_than_one_job():
    config = Settings(_env_file=None, max_jobs=20)
    assert config.max_jobs == 20


def test_workflow_analyses_every_job_with_its_original_index():
    jd = StaticJDAnalyzer()
    retriever = CountingRetrieverStub()
    result = invoke(
        dependencies(CountingResumeParser(), jd, retriever=retriever),
        ["Python,Docker", "Python,SQL"],
        selected=0,
    )
    report = result["final_report"]

    assert jd.calls == [0, 1]
    assert [job.job_index for job in report.job_profiles] == [0, 1]
    assert [match.job_index for match in report.match_results] == [0, 1]
    assert report.status == "success"
    assert report.batch_statistics.total_jobs == 2
    assert report.batch_statistics.valid_jobs == 2
    assert report.batch_statistics.failed_jobs == 0


def test_selected_job_decides_which_gap_and_plan_are_reported():
    retriever = CountingRetrieverStub()
    result = invoke(
        dependencies(CountingResumeParser(), StaticJDAnalyzer(), retriever=retriever),
        ["Python,Docker", "Python,SQL"],
        selected=1,
    )
    report = result["final_report"]

    assert report.selected_job_index == 1
    assert [gap.skill for gap in report.skill_gaps] == ["SQL"]
    assert report.learning_plan.job_index == 1
    assert [task.skill for task in report.learning_plan.tasks] == ["SQL"]


def test_one_failed_job_keeps_the_others_and_reports_partial():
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

    assert report.status == "partial"
    assert [job.job_index for job in report.job_profiles] == [0]
    assert list(report.job_errors) == [1]
    assert report.batch_statistics.total_jobs == 2
    assert report.batch_statistics.valid_jobs == 1
    assert report.batch_statistics.failed_jobs == 1


class CountingRetrieverStub:
    def __init__(self):
        self.calls: list[str] = []

    def retrieve(self, gap):
        from app.schemas.learning import RetrievedDocument

        self.calls.append(gap.skill)
        return [
            RetrievedDocument(
                doc_id=gap.skill.casefold(),
                chunk_id=f"{gap.skill.casefold()}:0",
                content=f"{gap.skill} practical learning guide",
                source=f"{gap.skill.casefold()}.md",
                score=1.0,
            )
        ]
