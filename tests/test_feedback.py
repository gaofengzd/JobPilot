"""Local feedback extraction with redaction and no side effects (R12.5–12.6)."""

from uuid import uuid4

from app.business.feedback import preview_feedback, redact
from app.schemas.library import LibraryJob


def _job(company, title, *, identity=None):
    return LibraryJob(
        id=identity or uuid4(),
        text=f"JD：{title}",
        source=None,
        title=title,
        company=company,
        city=None,
        interest="pending",
        note="",
        card_label=None,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


def test_relative_date_is_ambiguous():
    result = preview_feedback("明天下午三点视频面试", [])
    assert result.candidates
    assert all(candidate.ambiguous for candidate in result.candidates)
    assert "日期" in result.ambiguous_fields


def test_absolute_date_parsed():
    result = preview_feedback("2026年1月15日 面试，请准时参加", [])
    assert result.candidates
    candidate = next(c for c in result.candidates if c.event_kind == "interview")
    assert candidate.date == "2026-01-15"
    assert not candidate.ambiguous


def test_redact_masks_credentials():
    text = "会议号 123 456 789，密码 8888，电话 13812345678，邮箱 hr@example.com"
    cleaned = redact(text)
    assert "13812345678" not in cleaned
    assert "hr@example.com" not in cleaned
    assert "123 456 789" not in cleaned
    assert "已屏蔽" in cleaned


def test_duplicate_ocr_has_no_side_effect():
    jobs = [_job("甲公司", "后端开发")]
    text = "感谢您投递甲公司后端开发岗位，已收到您的简历"
    first = preview_feedback(text, jobs)
    second = preview_feedback(text, jobs)
    assert first.model_dump() == second.model_dump()
    assert first.matched_job_ids == [jobs[0].id]


def test_same_company_same_title_matches_all():
    a = _job("甲公司", "后端开发")
    b = _job("甲公司", "后端开发")
    result = preview_feedback("甲公司后端开发岗位邀请您参加面试", [a, b])
    assert set(result.matched_job_ids) == {a.id, b.id}


def test_event_kind_detection():
    assert preview_feedback("恭喜您获得 offer", []).candidates[0].event_kind == "offer"
    assert preview_feedback("很遗憾您未通过本次面试", []).candidates[0].event_kind == "rejected"
