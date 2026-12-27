"""Deterministic ATS diagnostics (R11.2–11.4)."""

from app.business.ats_review import (
    compute_date_consistency,
    compute_skills_coverage,
    keyword_in_text,
)
from app.schemas.job import JobProfile
from app.schemas.resume_variant import (
    ResumeBullet,
    ResumeDocument,
    ResumeEntry,
    ResumeSection,
)


def _experience(start, end, entry_id="exp-0"):
    return ResumeEntry(
        entry_id=entry_id,
        order=0,
        kind="experience",
        heading="后端实习",
        protected={"start": start, "end": end},
        bullets=[ResumeBullet(bullet_id=f"{entry_id}-0", order=0, text="负责接口开发。")],
    )


def _document(entries):
    return ResumeDocument(
        sections=[ResumeSection(section_id="s0", title="实习/工作经历", order=0, entries=entries)]
    )


def test_uniform_date_consistency():
    doc = _document([_experience("2025-09", "2026-01"), _experience("2024-09", "2025-08", "exp-1")])
    assert compute_date_consistency(doc) == 100.0


def test_mixed_date_formats_are_partial():
    doc = _document(
        [_experience("2025-09", "至今"), _experience("2024年9月", "2025年8月", "exp-1")]
    )
    consistency = compute_date_consistency(doc)
    assert consistency is not None and consistency < 100.0


def test_present_marker_is_ignored():
    doc = _document([_experience("2025-09", "至今"), _experience("2024-09", "2025-08", "exp-1")])
    assert compute_date_consistency(doc) == 100.0


def test_fewer_than_two_dates_is_unknown():
    doc = _document([_experience("2025-09", "至今")])
    assert compute_date_consistency(doc) is None


def test_skill_coverage_respects_java_javascript_boundary():
    doc = _document(
        [
            ResumeEntry(
                entry_id="skill-0",
                order=0,
                kind="skill",
                heading="技能",
                bullets=[ResumeBullet(bullet_id="s0", order=0, text="JavaScript")],
            )
        ]
    )
    job = JobProfile(job_index=0, title="工程师", required_skills=["Java", "JavaScript"])
    assert compute_skills_coverage(doc, job) == 50.0


def test_skill_coverage_empty_denominator():
    doc = _document([])
    job = JobProfile(job_index=0, title="工程师", required_skills=[], preferred_skills=[])
    assert compute_skills_coverage(doc, job) is None


def test_keyword_boundaries():
    assert not keyword_in_text("python", "pythonic is a term")
    assert keyword_in_text("python", "using python daily")
    assert keyword_in_text("机器学习", "我熟悉机器学习相关方法")
    assert keyword_in_text("C++", "用 C++ 开发")
