"""Resume tailoring guards: number/term preservation and semantic flags."""

from app.business.resume_guard import (
    escalated_responsibility,
    guard_text,
    negation_flipped,
    novel_numbers,
    novel_terms,
)


def test_ascii_number_preserved():
    assert not novel_numbers("cut latency by 20ms", "cut latency by 20ms")
    assert novel_numbers("cut latency by 20ms", "cut latency by 30ms")


def test_decimal_percent_not_merged():
    # 2.0% and 20% are different claims; punctuation is never stripped to merge them.
    assert novel_numbers("提升 2.0%", "提升 20%")
    assert novel_numbers("提升 20%", "提升 2.0%")
    assert not novel_numbers("提升 2.0%", "提升 2.0%")


def test_chinese_quantity_words():
    assert not novel_numbers("团队约三百人", "团队约三百人")
    assert novel_numbers("团队约三百人", "团队约五百人")
    assert novel_numbers("提升百分之二十", "提升百分之三十")


def test_date_components_not_flagged():
    assert not novel_numbers("2025年9月入职", "2025年9月入职")
    assert not novel_numbers("2025.09 - 至今", "2025.09 - 至今")


def test_tech_terms_keep_separators():
    assert novel_terms("用 C++ 开发", "用 C# 开发") == {"c#"}
    assert novel_terms("用 .NET 开发", "用 .NET 开发") == set()


def test_guard_blocks_invented_number_and_term():
    blocked = guard_text("优化接口，P95 延迟 20ms", "优化接口，P95 延迟 30ms")
    assert blocked.verdict == "block"
    assert any("数字" in reason for reason in blocked.reasons)

    term_blocked = guard_text("用 Vue 完成看板", "用 FastAPI 完成看板")
    assert term_blocked.verdict == "block"


def test_escalation_needs_confirmation():
    assert escalated_responsibility("参与核心模块开发", "主导核心模块开发")
    assert not escalated_responsibility("主导核心模块开发", "主导核心模块开发")
    verdict = guard_text("参与核心模块开发", "主导核心模块开发")
    assert verdict.verdict == "needs_confirmation"


def test_negation_flip_needs_confirmation():
    assert negation_flipped("项目未能上线", "项目成功上线")
    verdict = guard_text("项目未能上线", "项目成功上线")
    assert verdict.verdict == "needs_confirmation"


def test_guard_passes_unchanged_text():
    assert guard_text("负责接口开发", "负责接口开发").verdict == "pass"


def test_cjk_adjacent_numbers_are_claims():
    assert guard_text("缓存优化", "缓存优化提升20%").verdict == "block"
    assert guard_text("缓存优化", "缓存优化提升 20%").verdict == "block"
    assert guard_text("缓存优化", "服务3万用户").verdict == "block"
    assert guard_text("缓存优化", "缓存优化提升２０％").verdict == "block"
    assert novel_numbers("服务 3 人", "服务 3 万用户")
    assert not novel_numbers("使用 Python 3.11", "使用 Python 3.11")
    assert not novel_numbers("缓存优化提升20%", "缓存优化提升 20%")


def test_business_guard_does_not_depend_on_agent_private_function():
    import app.business.resume_guard as guard

    assert guard.novel_terms.__module__ == "app.business.resume_guard"
