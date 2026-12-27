"""Local feedback extraction from pasted text or an OCR'd message (R12.5–12.6).

No model and no write to the library: this only proposes candidates for the
user to confirm.  Phone numbers, emails and meeting credentials are redacted
before anything is shown.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from uuid import UUID

from app.schemas.library import LibraryJob
from app.schemas.tracking import FeedbackCandidate, FeedbackPreview

# 顺序即优先级：否定结论与录用结论最明确，其次笔试、面试，最弱是通用回执。
EVENT_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("rejected", ("遗憾", "未通过", "不匹配", "婉拒", "未能通过", "不符合")),
    ("offer", ("offer", "录用", "录取", "发放录用", "录用通知")),
    ("written_test", ("笔试", "测评", "在线测试", "机考")),
    ("interview", ("面试", "一面", "二面", "三面", "终面", "面谈", "视频面试")),
    ("replied", ("感谢您", "已收到", "收到您的", "感谢投递")),
]

_PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_MEETING = re.compile(
    r"(?:会议号|会议\s*ID|腾讯会议|Zoom|密码|口令|接入码|access\s*code)\s*[:：]?\s*[\d\s-]{6,}",
    re.I,
)
_ABS_DATE = re.compile(r"(\d{4})\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})\s*日?")
_REL_DATE = re.compile(r"(今天|明天|后天|下周[一二三四五六日天]|明早|明晚|本周[一二三四五六日天])")

_SENTENCE = re.compile(r"[^。！？!?\n]+[。！？!?]?")


def redact(text: str) -> str:
    text = _PHONE.sub("[电话已屏蔽]", text)
    text = _EMAIL.sub("[邮箱已屏蔽]", text)
    text = _MEETING.sub("[会议凭据已屏蔽]", text)
    return text


def _event_kind(text: str) -> str | None:
    lowered = text.casefold()
    for kind, keywords in EVENT_KEYWORDS:
        for keyword in keywords:
            if keyword.casefold() in lowered:
                return kind
    return None


def _parse_date(text: str) -> str | None:
    match = _ABS_DATE.search(text)
    if match:
        try:
            return date(int(match[1]), int(match[2]), int(match[3])).isoformat()
        except ValueError:
            return None
    return None


def _relative_date(text: str) -> bool:
    return bool(_REL_DATE.search(text))


def preview_feedback(
    text: str, jobs: list[LibraryJob], *, message_time: datetime | None = None
) -> FeedbackPreview:
    cleaned = redact(text)
    sentences = [s.strip() for s in _SENTENCE.findall(cleaned) if s.strip()]

    candidates: list[FeedbackCandidate] = []
    matched: set[UUID] = set()
    ambiguous: set[str] = set()

    for job in jobs:
        company = job.company or ""
        title = job.title or ""
        if company and company in cleaned:
            matched.add(job.id)
        if title and title in cleaned:
            matched.add(job.id)

    for sentence in sentences:
        kind = _event_kind(sentence)
        absolute = _parse_date(sentence)
        relative = _relative_date(sentence)
        if kind or absolute or relative:
            company = next(
                (job.company for job in jobs if job.company and job.company in sentence), None
            )
            title = next((job.title for job in jobs if job.title and job.title in sentence), None)
            if relative and not absolute:
                ambiguous.add("日期")
            candidates.append(
                FeedbackCandidate(
                    company=company,
                    title=title,
                    date=absolute,
                    event_kind=kind,  # type: ignore[arg-type]
                    quote=sentence,
                    ambiguous=relative and not absolute,
                )
            )

    if not candidates:
        ambiguous.add("未识别到可关联的事件，请手工选择")

    return FeedbackPreview(
        candidates=candidates,
        matched_job_ids=sorted(matched),
        ambiguous_fields=sorted(ambiguous),
    )
