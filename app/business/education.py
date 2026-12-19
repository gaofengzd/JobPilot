"""Extract and compare explicit education criteria without scoring them."""

import re
from collections.abc import Iterable

from app.schemas.candidate import CandidateProfile, Education
from app.schemas.common import EvidenceRef
from app.schemas.workbench import ConditionResult
from app.utils.resume_files import ResumeDocument

DEGREE = (
    r"博士(?:研究生|学位)?|硕士(?:研究生|学位)?|本科|学士(?:学位)?|研究生|大专|专科|"
    r"\b(?:ph\.?d\.?|doctorate|master(?:['’]s)?|bachelor(?:['’]s)?|associate(?:['’]s)?)\b"
)
DEGREE_RE = re.compile(DEGREE, re.I)
DEGREE_PHRASE = re.compile(
    rf"(?:{DEGREE})(?:\s*(?:[/／、]|或(?:者)?|\bor\b)\s*(?:{DEGREE}))*", re.I
)
LABEL = re.compile(r"^(?:(?:最低)?学历(?:要求)?|education(?: requirements?)?)\s*[:：]?\s*", re.I)
HARD_TAIL = re.compile(
    r"\s*(?:(?:及|或)?以上|起步|学历|学位|degree\b|or (?:higher|above)\b|"
    r"在读|在校(?:生)?|应届(?:生)?|毕业(?:生)?|(?:currently )?enrolled\b)",
    re.I,
)
OPEN = re.compile(
    r"^(?:学历)?(?:不限|不设限|无要求|不要求)|^no (?:degree|education) required\b", re.I
)
SOFT = re.compile(r"优先|加分|最好|为佳|preferred|desirable|a plus", re.I)
ENROLLED = re.compile(r"在读|在校|至今|预计毕业|\b(?:enrolled|present|current|ongoing)\b", re.I)
COMPLETED = re.compile(r"已毕业|已获|已取得|毕业生|\b(?:graduated|completed)\b", re.I)
EDUCATION_HEADER = re.compile(r"^(?:教育(?:经历|背景|信息)?|学习经历|education)\s*[:：]?$", re.I)
OTHER_HEADER = re.compile(
    r"^(?:个人(?:信息|总结|技能)|专业技能|实习经历|工作经历|项目经历|竞赛经历|"
    r"技能清单|获奖(?:情况|经历)?|自我评价|研究经历|"
    r"(?:work |professional |internship )?experience|projects?|"
    r"(?:technical )?skills|awards?|honors?|publications?|certifications?|summary)\s*[:：]?$",
    re.I,
)
COURSEWORK = re.compile(r"主修|课程|奖学金|导师|课题|求职|意向|coursework", re.I)
COURSE_LABEL = re.compile(
    r"^(?:主修课程|相关课程|核心课程|coursework|relevant courses)\s*[:：]\s*", re.I
)
BULLET = re.compile(r"^(?:[-•*#]+\s*|\d+\s*[、.．)）]\s*)*")
RESUME_STUDY_STATUS = re.compile(
    r"在读|在校|至今|预计毕业|已毕业|\b(?:present|current|enrolled|graduated)\b", re.I
)


def education_evidence(lines: Iterable[tuple[str, str]], source_id: str) -> list[EvidenceRef]:
    """Return short original JD clauses that state an education criterion."""
    refs = []
    for locator, line in lines:
        for raw in re.split(r"[，,。；;!?！？]", line):
            clause = BULLET.sub("", raw.strip()).strip()
            label = LABEL.match(clause)
            body = clause[label.end() :] if label else clause
            if not body:
                continue
            degree = DEGREE_PHRASE.search(body) if label is not None else DEGREE_PHRASE.match(body)
            if (OPEN.match(body) and (label or body.casefold().startswith("no "))) or (
                degree is not None
                and (
                    label is not None
                    or not body[degree.end() :].strip()
                    or HARD_TAIL.match(body[degree.end() :])
                    or SOFT.match(body[degree.end() :].lstrip())
                )
            ):
                refs.append(EvidenceRef(source_id=source_id, quote=clause, locator=locator))
    return refs


def _rank_set(value: str) -> frozenset[int]:
    value = value.casefold()
    if value.startswith(("博士", "ph", "doctorate")):
        return frozenset({4})
    if value.startswith(("硕士", "master")):
        return frozenset({3})
    if value == "研究生":
        return frozenset({3, 4})
    if value.startswith(("本科", "学士", "bachelor")):
        return frozenset({2})
    return frozenset({1})


def _levels(text: str) -> frozenset[int]:
    return frozenset(level for match in DEGREE_RE.finditer(text) for level in _rank_set(match[0]))


def _resume_education_rows(document: ResumeDocument) -> list[tuple[Education, EvidenceRef]]:
    rows = []
    remaining = 0
    for locator, line in document.lines:
        text = BULLET.sub("", line).strip()
        if EDUCATION_HEADER.fullmatch(text):
            remaining = 5
            continue
        label = LABEL.match(text)
        if remaining and OTHER_HEADER.fullmatch(text):
            remaining = 0
        if (remaining or label) and not COURSEWORK.search(text):
            degree = DEGREE_RE.search(text, label.end() if label else 0)
            if degree is not None:
                status = RESUME_STUDY_STATUS.search(text)
                rows.append(
                    (
                        Education(degree=degree[0], end_date=status[0] if status else None),
                        EvidenceRef(source_id=document.source_id, quote=line, locator=locator),
                    )
                )
        remaining = max(0, remaining - 1)
    return rows


def complete_resume_education(
    profile: CandidateProfile, document: ResumeDocument
) -> CandidateProfile:
    """Restore a missed literal degree or enrollment marker from a resume education row."""
    rows = _resume_education_rows(document)
    education = list(profile.education)
    evidence = list(profile.evidence)
    for row, ref in rows:
        equivalent = [
            item for item in education if _levels(item.degree or "") == _levels(row.degree or "")
        ]
        if not equivalent:
            education.append(row)
        elif not equivalent[0].end_date and row.end_date:
            idx = education.index(equivalent[0])
            education[idx] = equivalent[0].model_copy(update={"end_date": row.end_date})
        else:
            continue
        if not any((item.quote, item.locator) == (ref.quote, ref.locator) for item in evidence):
            evidence.append(ref)
    for locator, line in document.lines:
        if COURSE_LABEL.match(BULLET.sub("", line.strip())) and not any(
            (item.quote, item.locator) == (line, locator) for item in evidence
        ):
            evidence.append(EvidenceRef(source_id=document.source_id, quote=line, locator=locator))
    if education == profile.education and evidence == profile.evidence:
        return profile
    return profile.model_copy(update={"education": education, "evidence": evidence})


def compare_education(
    requirement: str | None,
    jd_text: str,
    candidate: CandidateProfile | None,
    document: ResumeDocument,
    index: int,
) -> ConditionResult | None:
    job_id = f"job:{index}"
    lines = [(f"line:{n}", line) for n, line in enumerate(jd_text.splitlines(), 1)]
    refs = education_evidence(lines, job_id)
    if not refs and requirement:
        for locator, line in lines:
            if requirement in line:
                refs.append(EvidenceRef(source_id=job_id, quote=requirement, locator=locator))
                break
    if not refs:
        return None

    hard = [ref for ref in refs if not SOFT.search(ref.quote)]
    if not hard:
        return ConditionResult(
            key="education",
            status="unknown",
            detail="学历是优先项，JD 未给出硬性门槛",
            evidence=refs[0],
            additional_evidence=refs[1:],
        )
    criteria = {_education_rule(ref.quote) for ref in hard}
    outcome, detail = "unknown", "学历条件待确认"
    supporting = []
    if len(criteria) == 1:
        rule = next(iter(criteria))
        outcome, detail, supporting = _compare_rule(rule, candidate, document)
    return ConditionResult(
        key="education",
        status=outcome,
        detail=detail,
        evidence=hard[0],
        additional_evidence=[ref for ref in refs if ref != hard[0]] + supporting,
    )


def _education_rule(text: str) -> tuple[frozenset[int], str]:
    body = LABEL.sub("", text)
    if OPEN.match(body):
        return frozenset(), "open"
    levels = _levels(body)
    if levels and (
        re.search(r"最低学历|最低.{0,4}学历", text)
        or re.search(r"以上|起步|\bor (?:higher|above)\b", body, re.I)
    ):
        levels = frozenset(range(min(levels), 5))
    if re.search(r"应届|全日制|统招|专业|年级|\d{2,4}\s*届", body):
        return levels, "unknown"
    has_enrolled = bool(ENROLLED.search(body))
    has_completed = bool(re.search(r"毕业|已获|已取得", body) or COMPLETED.search(body))
    if has_enrolled and has_completed:
        return levels, "degree"
    if has_enrolled:
        return levels, "enrolled"
    if has_completed:
        return levels, "completed"
    return levels, "degree"


def _compare_rule(rule, candidate, document):
    levels, status = rule
    if status == "open":
        return "fit", "JD 明确不限学历", []
    if not levels or status == "unknown" or candidate is None:
        return "unknown", "请确认学历及在读或毕业条件", []
    rows = _resume_education_rows(document)
    degrees = [item for item in candidate.education if _levels(item.degree or "")]
    for item in degrees:
        item_levels = _levels(item.degree or "")
        if not item_levels <= levels:
            continue
        text = " ".join((item.degree or "", item.end_date or ""))
        if status == "enrolled" and (not ENROLLED.search(text) or COMPLETED.search(text)):
            continue
        if status == "completed" and not COMPLETED.search(text):
            continue
        evidence = [
            ref
            for row, ref in rows
            if _levels(row.degree or "") == item_levels
            and (status == "degree" or (row.end_date and row.end_date in text))
        ]
        if not evidence:
            evidence = [
                ref
                for ref in candidate.evidence
                if item.degree
                and item.degree in ref.quote
                and (status == "degree" or (item.end_date and item.end_date in ref.quote))
            ]
        return "fit", f"简历学历符合 JD（{item.degree}）", evidence[:1]
    if degrees and max(level for item in degrees for level in _levels(item.degree or "")) < min(
        levels
    ):
        degree_levels = {_levels(item.degree or "") for item in degrees}
        evidence = [ref for row, ref in rows if _levels(row.degree or "") in degree_levels]
        if not evidence:
            evidence = [
                ref
                for ref in candidate.evidence
                if any(item.degree and item.degree in ref.quote for item in degrees)
            ]
        return "conflict", "简历列明的学历低于 JD 要求", evidence[:1]
    return "unknown", "请确认简历中的学历及在读或毕业状态", []
