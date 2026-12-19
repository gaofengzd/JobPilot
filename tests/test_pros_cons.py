"""Grounded pros/cons extraction (Phase 3 of the job-hunt upgrade)."""

import pytest
from pydantic import ValidationError

from app.agents.jd_analyzer import build_job_document
from app.agents.pros_cons import ProsConsExtractor, ground_pros_cons
from app.core.exceptions import JobGroundingError, ModelCallError
from app.schemas.common import EvidenceRef
from app.schemas.job import JobProfile
from app.schemas.match import MatchResult
from app.schemas.pros_cons import (
    MAX_POINTS_PER_SIDE,
    JobPoint,
    JobProsCons,
    PointDraft,
    ProsConsDraft,
)
from app.schemas.report import FinalReport
from tests.test_multi_jd import CountingRetrieverStub
from tests.test_workflow import CountingResumeParser, StaticJDAnalyzer, dependencies, invoke

POSTING = "\n".join(
    [
        "后端工程师",
        "薪资：15k-25k",
        "福利：五险一金、弹性工作",
        "任职要求：",
        "- 3 年以上 Python 开发经验",
        "需要频繁出差",
    ]
)


def document(text: str = POSTING):
    return build_job_document(text, source_id="job:0")


def point(summary: str, detail: str) -> PointDraft:
    return PointDraft(summary=summary, detail=detail)


def test_points_that_the_posting_never_states_are_dropped():
    draft = ProsConsDraft(
        pros=[
            point("五险一金", "福利：五险一金、弹性工作"),
            point("高薪", "月薪 40k 起，年终 6 个月"),
        ],
        cons=[point("出差", "需要频繁出差")],
    )
    result = ground_pros_cons(draft, document(), job_index=0)

    assert [item.summary for item in result.pros] == ["五险一金"]
    assert [item.summary for item in result.cons] == ["出差"]
    assert result.job_index == 0


def test_evidence_is_derived_from_the_located_span():
    draft = ProsConsDraft(
        pros=[point("薪资", "薪资：15k-25k")],
        cons=[point("出差", "需要频繁出差")],
    )
    result = ground_pros_cons(draft, document(), job_index=0)

    salary = result.pros[0].evidence[0]
    assert (salary.source_id, salary.quote, salary.locator) == (
        "job:0",
        "薪资：15k-25k",
        "line:2",
    )
    assert result.cons[0].evidence[0].locator == "line:6"


def test_retyped_punctuation_still_locates_but_the_quote_is_kept_as_written():
    draft = ProsConsDraft(pros=[point("薪资", "薪资: 15k-25k")])
    result = ground_pros_cons(draft, document(), job_index=0)

    assert result.pros[0].detail == "薪资: 15k-25k"
    assert result.pros[0].evidence[0].locator == "line:2"


def test_a_sentence_labelled_both_ways_is_dropped_from_both_sides():
    contested = "福利：五险一金、弹性工作"
    draft = ProsConsDraft(
        pros=[point("弹性工作", contested)],
        cons=[point("弹性工作", contested)],
    )
    result = ground_pros_cons(draft, document(), job_index=0)

    assert result.pros == []
    assert result.cons == []


def test_repeated_points_on_one_side_are_collapsed():
    draft = ProsConsDraft(
        pros=[
            point("五险一金", "福利：五险一金、弹性工作"),
            point("福利", "福利：五险一金、弹性工作"),
        ]
    )
    result = ground_pros_cons(draft, document(), job_index=0)

    assert len(result.pros) == 1


def test_points_beyond_the_display_limit_are_trimmed_instead_of_rejected():
    text = "\n".join(f"条款{n}" for n in range(1, MAX_POINTS_PER_SIDE + 3))
    draft = ProsConsDraft(
        pros=[point(f"条款{n}", f"条款{n}") for n in range(1, MAX_POINTS_PER_SIDE + 3)]
    )
    result = ground_pros_cons(draft, build_job_document(text, source_id="job:0"), job_index=0)

    assert len(result.pros) == MAX_POINTS_PER_SIDE


@pytest.mark.parametrize("text", ["", "  \n "])
def test_an_empty_posting_fails_before_the_model_is_called(text):
    class UnusedLLM:
        def structured(self, schema, **kwargs):
            raise AssertionError("the model must not be called for an empty posting")

    with pytest.raises(JobGroundingError, match="no non-whitespace"):
        ProsConsExtractor(UnusedLLM()).analyze(text, job_index=0, source_id="job:0")


def test_the_extractor_sends_the_posting_with_line_locators():
    class RecordingLLM:
        def __init__(self):
            self.calls = []

        def structured(self, schema, **kwargs):
            self.calls.append((schema, kwargs))
            return ProsConsDraft(pros=[point("薪资", "薪资：15k-25k")])

    llm = RecordingLLM()
    result = ProsConsExtractor(llm).analyze(POSTING, job_index=3, source_id="job:3")

    schema, call = llm.calls[0]
    assert schema is ProsConsDraft
    assert "[line:2] 薪资：15k-25k" in call["text"]
    assert "verbatim" in call["instruction"]
    assert result.job_index == 3
    assert result.pros[0].evidence[0].source_id == "job:3"


class StubProsCons:
    """Deterministic stand-in for the extractor inside the workflow."""

    def __init__(self, failures=None):
        self.failures = set(failures or [])
        self.calls: list[int] = []

    def analyze(self, text, *, job_index, source_id=None, request_id=None):
        self.calls.append(job_index)
        if job_index in self.failures:
            raise ModelCallError("synthetic pros/cons failure")
        quote = "Required skills: " + text
        return JobProsCons(
            job_index=job_index,
            pros=[
                JobPoint(
                    summary="技能栈",
                    detail=quote,
                    evidence=[
                        EvidenceRef(source_id=f"job:{job_index}", quote=quote, locator="line:1")
                    ],
                )
            ],
        )


def test_workflow_rates_every_parsed_job():
    stub = StubProsCons()
    result = invoke(
        dependencies(
            CountingResumeParser(),
            StaticJDAnalyzer(),
            retriever=CountingRetrieverStub(),
            pros_cons=stub,
        ),
        ["Python,Docker", "Python,SQL"],
    )
    report = result["final_report"]

    assert stub.calls == [0, 1]
    assert [item.job_index for item in report.pros_cons] == [0, 1]
    assert report.status == "success"


def test_a_failing_extractor_degrades_to_a_warning_not_a_failed_run():
    result = invoke(
        dependencies(
            CountingResumeParser(),
            StaticJDAnalyzer(),
            retriever=CountingRetrieverStub(),
            pros_cons=StubProsCons(failures={1}),
        ),
        ["Python,Docker", "Python,SQL"],
    )
    report = result["final_report"]

    assert [item.job_index for item in report.pros_cons] == [0]
    assert report.status == "success"
    assert any("岗位 1" in warning for warning in report.warnings)


def test_a_posting_that_failed_to_parse_is_not_rated():
    stub = StubProsCons()
    result = invoke(
        dependencies(
            CountingResumeParser(),
            StaticJDAnalyzer(failures={1}),
            retriever=CountingRetrieverStub(),
            pros_cons=stub,
        ),
        ["Python,Docker", "broken"],
    )
    report = result["final_report"]

    assert stub.calls == [0]
    assert [item.job_index for item in report.pros_cons] == [0]
    assert report.status == "partial"


def test_report_rejects_pros_cons_for_a_job_that_was_not_parsed():
    with pytest.raises(ValidationError, match="unknown job"):
        FinalReport(
            request_id="pros",
            status="failed",
            errors=["no job"],
            pros_cons=[JobProsCons(job_index=5)],
        )


def test_report_rejects_two_entries_for_the_same_job():
    job = JobProfile(
        job_index=0,
        title="Engineer",
        required_skills=["Python"],
        evidence=[EvidenceRef(source_id="jd:0", quote="Python", locator="line:1")],
    )
    with pytest.raises(ValidationError, match="repeat a job"):
        FinalReport(
            request_id="pros",
            status="partial",
            job_profiles=[job],
            match_results=[
                MatchResult(
                    job_index=0,
                    matched_required_skills=["Python"],
                    required_skill_coverage=1.0,
                    preferred_skill_coverage=0.0,
                    project_similarity=0.0,
                    project_similarity_available=False,
                )
            ],
            pros_cons=[JobProsCons(job_index=0), JobProsCons(job_index=0)],
        )
