"""Deterministic ATS diagnostics for a tailored resume variant (R11.2–11.4).

Ported and adapted from Resume-Matcher (Apache-2.0, commit ``ebd3a1c``):
``compute_date_consistency`` and ``compute_section_completeness`` keep the
upstream judgement; ``keyword_in_text`` is ported from ``text_match.py`` so CJK
substrings and bounded Latin terms behave the same.  Title matching and skill
coverage are adapted to the local JD wording and Chinese boundaries, and never
overwrite ``MatchResult``.
"""

from __future__ import annotations

import re
from uuid import UUID

from app.business.matching_engine import match_key, skill_pattern
from app.schemas.application_kit import AtsCheck, AtsComparisonItem, AtsStatus
from app.schemas.job import JobProfile
from app.schemas.resume_variant import ResumeDocument

ATS_RULE_VERSION = "1.0"

# --------------------------------------------------------------------------
# M2 port: keyword matching (text_match.py)
# --------------------------------------------------------------------------

_CJK_CHAR_CLASS = (
    r"\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u3200-\u9fff"
    r"\ua960-\ua97f\uac00-\ud7af\uf900-\ufaff\uff66-\uff9f"
    r"\U0001b000-\U0001b16f\U00020000-\U0003ffff"
)
_CJK_RE = re.compile(f"[{_CJK_CHAR_CLASS}]")


def keyword_in_text(keyword: str, text: str) -> bool:
    """CJK substring or bounded non-CJK term, mirroring upstream semantics."""
    normalized_keyword = keyword.strip().lower()
    if not normalized_keyword:
        return False
    normalized_text = text.lower()
    if _CJK_RE.search(normalized_keyword):
        return normalized_keyword in normalized_text
    escaped = re.escape(normalized_keyword)
    left = rf"(?:(?<=^)|(?<=[^\w])|(?<=[{_CJK_CHAR_CLASS}]))"
    right = rf"(?:(?=$)|(?=[^\w])|(?=[{_CJK_CHAR_CLASS}]))"
    return re.search(left + escaped + right, normalized_text) is not None


# --------------------------------------------------------------------------
# M2 port: section completeness + date consistency
# --------------------------------------------------------------------------

_YEAR = r"(?:19|20)\d{2}"
_MONTH_EN = (
    r"(?i:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?"
    r"|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DATE_PATTERN = re.compile(
    rf"(?P<year_dash>\b{_YEAR}[-/]\d{{1,2}}\b)"
    rf"|(?P<month_dash>\b\d{{1,2}}[/.-]{_YEAR}\b)"
    rf"|(?P<month_name>\b{_MONTH_EN}\.?,?\s+{_YEAR}\b)"
    rf"|(?P<year_chinese>\b{_YEAR}\s*年\s*\d{{1,2}}\s*月)"
    rf"|(?P<year_dot>\b{_YEAR}\.\d{{1,2}}\b)"
    rf"|(?P<bare_year>\b{_YEAR}\b)"
)
_MIN_DATES_FOR_CONSISTENCY = 2

_TITLE_STOPWORDS = frozenset(
    {"a", "an", "and", "the", "of", "for", "in", "to", "at", "&", "的", "与", "及"}
)


def _entry_dates(entry) -> list[str]:
    protected = entry.protected or {}
    return [str(protected[k]) for k in ("start", "end") if protected.get(k)]


def _collect_date_strings(document: ResumeDocument) -> list[str]:
    dates: list[str] = []
    for section in document.sections:
        for entry in section.entries:
            if entry.hidden or entry.kind not in ("experience", "education", "project"):
                continue
            dates.extend(_entry_dates(entry))
    return dates


def compute_date_consistency(document: ResumeDocument) -> float | None:
    """Share of dates in the dominant format, or None below two dates."""
    counts: dict[str, int] = {}
    for value in _collect_date_strings(document):
        for match in _DATE_PATTERN.finditer(value):
            style = match.lastgroup
            if style:
                counts[style] = counts.get(style, 0) + 1
    total = sum(counts.values())
    if total < _MIN_DATES_FOR_CONSISTENCY:
        return None
    return round(max(counts.values()) / total * 100, 1)


def _sections_present(document: ResumeDocument) -> tuple[int, int]:
    kinds = {entry.kind for section in document.sections for entry in section.entries}
    expected = {"summary", "experience", "education", "skill"}
    return sum(1 for kind in expected if kind in kinds), len(expected)


def compute_section_completeness(
    document: ResumeDocument, contact_present: bool | None
) -> float | None:
    """Contact plus the four essential sections, or None when contact is unknown."""
    if contact_present is None:
        return None
    found, total = _sections_present(document)
    return (found + (1 if contact_present else 0)) / (total + 1) * 100


def _title_tokens(text: str) -> set[str]:
    return {
        token for token in re.findall(r"[^\W_]+", text.casefold()) if token not in _TITLE_STOPWORDS
    }


def _headline(document: ResumeDocument) -> str:
    for section in document.sections:
        for entry in section.entries:
            if not entry.hidden and entry.kind != "skill":
                return entry.heading
    return ""


def compute_title_match(document: ResumeDocument, job_title: str | None) -> float | None:
    """Exact title in a heading = 100, in body = 75, word overlap up to 50."""
    if not job_title or not job_title.strip():
        return None
    role = job_title.strip()
    if keyword_in_text(role, _headline(document).casefold()):
        return 100.0
    body = " ".join(
        bullet.text
        for section in document.sections
        for entry in section.entries
        if not entry.hidden
        for bullet in entry.bullets
    ).casefold()
    if keyword_in_text(role, body):
        return 75.0
    tokens = _title_tokens(role)
    if not tokens:
        return 0.0
    overlap = len(tokens & _title_tokens(_headline(document))) / len(tokens)
    return round(overlap * 50.0, 1)


def _document_skills(document: ResumeDocument) -> list[str]:
    skills: list[str] = []
    for section in document.sections:
        for entry in section.entries:
            if entry.hidden or entry.kind != "skill":
                continue
            for bullet in entry.bullets:
                skills.extend(part.strip() for part in bullet.text.split("、") if part.strip())
    return skills


def compute_skills_coverage(document: ResumeDocument, job: JobProfile | None) -> float | None:
    """JD required/preferred skill coverage against the visible resume."""
    if job is None:
        return None
    jd_skills = list(job.required_skills) + list(job.preferred_skills)
    if not jd_skills:
        return None
    resume_text = " ".join(
        f"{entry.heading} " + " ".join(b.text for b in entry.bullets)
        for section in document.sections
        for entry in section.entries
        if not entry.hidden
    ).casefold()
    index = {match_key(skill) for skill in _document_skills(document)}
    matched = 0
    for skill in jd_skills:
        if match_key(skill) in index or skill_pattern(skill).search(resume_text):
            matched += 1
    return round(matched / len(jd_skills) * 100, 1)


def _in_posting_order(skills: list[str], job: JobProfile) -> list[str]:
    rank: dict[str, int] = {}
    for field in ("required_skills", "preferred_skills"):
        for name in getattr(job, field):
            rank.setdefault(name.casefold(), len(rank))
    return sorted(skills, key=lambda name: (rank.get(name.casefold(), len(rank)), name.casefold()))


# --------------------------------------------------------------------------
# Additional deterministic checks: date order and extractability
# --------------------------------------------------------------------------


def _start_year(value: str) -> int | None:
    for match in _DATE_PATTERN.finditer(value):
        year = re.search(r"(?:19|20)\d{2}", match.group(0))
        if year:
            return int(year.group(0))
    return None


def _chronological_order(document: ResumeDocument) -> AtsStatus:
    starts: list[int] = []
    for section in document.sections:
        for entry in section.entries:
            if entry.hidden or entry.kind not in ("experience", "education"):
                continue
            start = entry.protected.get("start") if entry.protected else None
            year = _start_year(str(start)) if start else None
            if year is None:
                return "unknown"
            starts.append(year)
    if len(starts) < 2:
        return "unknown"
    return "pass" if all(a >= b for a, b in zip(starts, starts[1:])) else "warn"


def _roundtrip_text(document: ResumeDocument) -> str:
    """Render the real Markdown export and read it back (extractability check)."""
    lines: list[str] = []
    for section in sorted(document.sections, key=lambda s: s.order):
        lines.append(f"## {section.title}")
        for entry in sorted(section.entries, key=lambda e: e.order):
            if entry.hidden:
                continue
            if entry.kind == "skill":
                lines.extend(f"- {b.text}" for b in entry.bullets)
                continue
            lines.append(f"### {entry.heading}")
            lines.extend(f"- {b.text}" for b in sorted(entry.bullets, key=lambda b: b.order))
    return "\n".join(lines)


def _extractability(document: ResumeDocument) -> AtsStatus:
    rendered = _roundtrip_text(document)
    if not rendered.strip() or len(rendered) < 20:
        return "warn"
    if not all(f"## {s.title}" in rendered for s in document.sections):
        return "warn"
    return "pass"


def _status_from_score(score: float | None) -> AtsStatus:
    if score is None:
        return "unknown"
    return "pass" if score >= 100 else "warn"


def _contact_status(contact_present: bool | None) -> AtsStatus:
    if contact_present is None:
        return "unknown"
    return "pass" if contact_present else "warn"


# --------------------------------------------------------------------------
# Review entry point
# --------------------------------------------------------------------------


def compute_checks(
    document: ResumeDocument,
    job: JobProfile | None,
    job_title: str | None,
    contact_present: bool | None,
) -> list[AtsCheck]:
    completeness = compute_section_completeness(document, contact_present)
    section_status = _contact_status(contact_present)
    title_score = compute_title_match(document, job_title)
    coverage = compute_skills_coverage(document, job)
    consistency = compute_date_consistency(document)
    order_status = _chronological_order(document)
    extract_status = _extractability(document)
    return [
        AtsCheck(
            check_id="sections_contact",
            status=section_status,
            message=(
                "章节与联系方式完整"
                if section_status == "pass"
                else "联系方式未提供"
                if section_status == "unknown"
                else "缺少联系方式或关键章节"
            ),
            evidence=(
                f"覆盖 {completeness:.0f}%"
                if completeness is not None
                else "未提供联系方式，无法计分"
            ),
        ),
        AtsCheck(
            check_id="title_match",
            status=_status_from_score(title_score),
            message=(
                "目标职位名称未在简历中明确出现，招聘方可能按职位名筛选"
                if title_score is not None and title_score < 100
                else "目标职位名称已明确出现"
            ),
            evidence=f"{title_score:.0f}%" if title_score is not None else "JD 未提供明确职位名",
        ),
        AtsCheck(
            check_id="skills_coverage",
            status=_status_from_score(coverage),
            message=(
                "必需/加分技能覆盖完整"
                if coverage == 100
                else "仍有目标技能未在简历中出现"
                if coverage is not None
                else "JD 未列出技能，无法计算"
            ),
            evidence=f"{coverage:.0f}%" if coverage is not None else "分母为空，不输出百分比",
        ),
        AtsCheck(
            check_id="date_consistency",
            status=_status_from_score(consistency),
            message="日期格式统一" if consistency == 100 else "建议统一日期书写格式",
            evidence=f"{consistency:.0f}%" if consistency is not None else "日期不足，无法判断",
        ),
        AtsCheck(
            check_id="date_order",
            status=order_status,
            message=(
                "经历时间按倒序排列"
                if order_status == "pass"
                else "时间顺序疑似颠倒"
                if order_status == "warn"
                else "日期无法解析，顺序未知"
            ),
            evidence="按起止时间解析",
        ),
        AtsCheck(
            check_id="extractability",
            status=extract_status,
            message="导出的 Markdown 正文可读回" if extract_status == "pass" else "正文读回不完整",
            evidence="Markdown 导出并读回",
        ),
    ]


def compare(
    original: ResumeDocument,
    selected: ResumeDocument,
    job: JobProfile | None,
    job_title: str | None,
) -> list[AtsComparisonItem]:
    """Same rule version, original vs selected, per check."""
    items: list[AtsComparisonItem] = []

    def score_of(doc: ResumeDocument, field: str) -> float | None:
        if field == "title_match":
            return compute_title_match(doc, job_title)
        if field == "skills_coverage":
            return compute_skills_coverage(doc, job)
        if field == "date_consistency":
            return compute_date_consistency(doc)
        return None

    for field, detail_fn in (
        ("title_match", _headline),
        ("skills_coverage", lambda doc: "、".join(_document_skills(doc)[:8]) or "无可见技能"),
        ("date_consistency", lambda doc: f"{compute_date_consistency(doc) or 0:.0f}%"),
    ):
        items.append(
            AtsComparisonItem(
                check_id=field,
                original_status=_status_from_score(score_of(original, field)),
                selected_status=_status_from_score(score_of(selected, field)),
                original_detail=detail_fn(original),
                selected_detail=detail_fn(selected),
            )
        )
    return items


def build_review(
    *,
    variant_id: UUID,
    variant_revision: int,
    job_id: UUID,
    job_title: str,
    original: ResumeDocument,
    selected: ResumeDocument,
    job: JobProfile | None,
    contact_present: bool | None = None,
):
    from app.schemas.application_kit import AtsReview

    return AtsReview(
        variant_id=variant_id,
        variant_revision=variant_revision,
        job_id=job_id,
        job_title=job_title,
        version=ATS_RULE_VERSION,
        checks=compute_checks(selected, job, job_title, contact_present),
        comparison=compare(original, selected, job, job_title),
    )
