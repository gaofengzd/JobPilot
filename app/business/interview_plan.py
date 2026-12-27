"""Deterministic, evidence-grounded interview plan with STAR+R outlines (R13.3–13.4).

Every question is derived from the saved report's grounded evidence and the
existing offline interview card; no model is called.  Outlines only restate the
original sentences they cite, so a plan can never claim a skill or a metric the
person did not actually record.  Missing numbers, division of labour or results
are marked ``请本人补充`` rather than guessed.
"""

from __future__ import annotations

import re
from uuid import UUID

from app.business.workbench import prepare_interview
from app.schemas.common import EvidenceRef
from app.schemas.dossier import FactContent
from app.schemas.interview_session import (
    CompanyNote,
    InterviewPlan,
    PlanCategory,
    PlanQuestion,
    StarStep,
)
from app.schemas.report import FinalReport
from app.schemas.resume_variant import FactRef
from app.schemas.workbench import ConditionResult

_NUMERIC = re.compile(r"\d|%|％|倍|次|人|元|万|提高|提升|降低|缩短|增至|减少|节省|优化")
_DIVISION = re.compile(r"负责|分工|协作|团队|独立|主导|配合|带领|沟通|推动")

_STAR_PROMPTS = {
    "situation": "先交代背景：这个项目或任务是为了解决什么问题？",
    "task": "说明你负责的具体部分、目标与当时的约束。",
    "action": "只写你本人做了什么、为什么这样做。",
    "result": "给出可核实的结果：数字、产物或他人反馈。",
    "reflection": "复盘：哪里做得好、哪里可以改进、学到了什么。",
}


def _missing_for(evidence: list[EvidenceRef], *, needs_example: bool) -> list[str]:
    missing: list[str] = []
    quotes = [item.quote for item in evidence]
    if needs_example:
        missing.append("本人真实例子")
    if quotes and not any(_NUMERIC.search(q) for q in quotes):
        missing.append("结果（数字或产物）")
    if quotes and not any(_DIVISION.search(q) for q in quotes):
        missing.append("分工与个人贡献")
    return missing


def _star(evidence: list[EvidenceRef], *, needs_example: bool) -> list[StarStep]:
    steps: list[StarStep] = []
    for label, prompt in _STAR_PROMPTS.items():
        needs_input = label == "result" and not any(_NUMERIC.search(q.quote) for q in evidence)
        if label in ("situation", "task") and needs_example:
            needs_input = True
        steps.append(
            StarStep(
                label=label,  # type: ignore[arg-type]
                prompt=prompt,
                evidence=evidence if label in ("situation", "result") else [],
                needs_input=needs_input,
            )
        )
    return steps


def _counter_question(job, company_notes: list[CompanyNote]) -> PlanQuestion:
    outline = [
        "从岗位职责、团队协作方式或成长空间中选择最关心的 2–3 点。",
        "避免只问薪资和假期，先了解工作内容与评价方式。",
    ]
    unverified = [note.title for note in company_notes if note.category == "unverified"]
    if unverified:
        outline.append("可向招聘方求证的公司资料：" + "、".join(unverified[:5]) + "。")
    return PlanQuestion(
        question_id="q-counter",
        category="counter",
        prompt="关于这个岗位，你有什么想向招聘方了解的吗？",
        jd_refs=job.evidence[:1],
        outline=outline,
        star=_star(job.evidence[:1], needs_example=False),
        missing_fields=[],
    )


def _behavior_question(report: FinalReport) -> PlanQuestion | None:
    candidate = report.candidate_profile
    if candidate is None or not candidate.experiences:
        return None
    return PlanQuestion(
        question_id="q-behavior",
        category="behavior",
        prompt="请举一个与他人协作完成任务的例子，说明你当时的角色和沟通方式。",
        outline=[
            "说明团队目标和你承担的角色。",
            "描述一次分歧或依赖，以及你如何沟通解决。",
            "说明结果和你对协作的反思。",
        ],
        star=_star(candidate.evidence[:2], needs_example=True),
        missing_fields=_missing_for(candidate.evidence[:2], needs_example=True),
    )


def _verification_question(
    report: FinalReport, job_index: int, conditions: list[ConditionResult]
) -> PlanQuestion | None:
    match = next((m for m in report.match_results if m.job_index == job_index), None)
    job = next((j for j in report.job_profiles if j.job_index == job_index), None)
    items: list[str] = []
    jd_refs: list[EvidenceRef] = []
    if conditions:
        unknown = [c.detail for c in conditions if c.status != "fit"]
        items.extend(unknown)
        jd_refs.extend(c.evidence for c in conditions if c.evidence)
    if match and match.missing_required_skills:
        skills = "、".join(match.missing_required_skills)
        items.append(f"必备技能尚未在简历中体现：{skills}")
    if not items:
        return None
    return PlanQuestion(
        question_id="q-verification",
        category="verification",
        prompt="关于岗位的以下要求，请说明你的实际情况。",
        jd_refs=[ref for ref in jd_refs if ref] or (job.evidence[:1] if job else []),
        outline=[
            "逐项说明你的真实情况，不夸大、不回避。",
            "暂时不满足的项，说明你如何弥补或何时可达到。",
        ],
        star=_star([ref for ref in jd_refs if ref], needs_example=True),
        missing_fields=items,
    )


def build_plan(
    report: FinalReport,
    job_index: int,
    *,
    session_id: UUID,
    job_id: UUID,
    source_label: str,
    variant_id: UUID | None,
    fact_refs: list[FactRef],
    conditions: list[ConditionResult],
    company_notes: list[CompanyNote],
) -> InterviewPlan:
    job = next((j for j in report.job_profiles if j.job_index == job_index), None)
    if job is None:
        raise ValueError("岗位画像缺失，无法生成面试计划")

    base = prepare_interview(report, job_index)
    questions: list[PlanQuestion] = []
    for index, item in enumerate(base.questions):
        needs_example = item.needs_personal_example
        is_gap = needs_example and not item.resume_evidence
        category: PlanCategory = "technical" if is_gap else "project"
        questions.append(
            PlanQuestion(
                question_id=f"q-{category}-{index}",
                category=category,
                prompt=item.question,
                jd_refs=item.jd_evidence,
                fact_refs=list(fact_refs),
                outline=list(item.outline),
                star=_star(item.resume_evidence or item.jd_evidence, needs_example=needs_example),
                missing_fields=_missing_for(item.resume_evidence, needs_example=needs_example),
            )
        )

    behavior = _behavior_question(report)
    if behavior:
        behavior.fact_refs = list(fact_refs)
        questions.append(behavior)
    verification = _verification_question(report, job_index, conditions)
    if verification:
        verification.fact_refs = list(fact_refs)
        questions.append(verification)
    counter = _counter_question(job, company_notes)
    counter.fact_refs = list(fact_refs)
    questions.append(counter)

    return InterviewPlan(
        session_id=session_id,
        job_id=job_id,
        job_title=job.title,
        source_label=source_label,
        variant_id=variant_id,
        questions=questions,
    )


def fact_content_matches(fact: FactContent, text: str) -> bool:
    """True when any recorded field of a fact is mentioned in ``text`` (grounding)."""
    needles = [fact.summary, fact.role, fact.notes]
    needles.extend(fact.results or [])
    needles.extend(fact.technologies or [])
    from app.utils.resume_files import normalize_text

    normalized = normalize_text(text)
    for needle in needles:
        if needle and normalize_text(needle) in normalized:
            return True
    return False
