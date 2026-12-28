"""Interview answer feedback: deterministic local check, optional assisted model (R13.5).

The local path never calls a model and never predicts a pass rate.  It only
restates which cited evidence the answer actually mentions, flags numeric
claims that are not backed by the question's evidence, and gives expression
suggestions.  ``assisted`` asks for explicit authorisation; without an LLM it
falls back to the local check and the answer is always kept.
"""

from __future__ import annotations

import re

from app.core.exceptions import JobPilotError
from app.core.logging import log_event
from app.schemas.interview_session import Feedback, PlanQuestion

logger = __import__("logging").getLogger("jobpilot")

_NUMBER = re.compile(
    r"\d+(?:\.\d+)?\s*(?:%|％|倍|人|元|万|次|天)?|百分之[一二三四五六七八九十百零]+"
)
_REFLECTION = re.compile(r"反思|改进|学到|复盘|不足|成长|教训")


def local_feedback(question: PlanQuestion, answer: str) -> Feedback:
    evidence_quotes = [ref.quote for step in question.star for ref in step.evidence]
    grounded = [quote for quote in evidence_quotes if quote and quote in answer]
    suggestions: list[str] = []
    if len(answer.strip()) < 20:
        suggestions.append("回答较短，建议用情境—任务—行动—结果—反思（STAR+R）展开。")
    numbers = _NUMBER.findall(answer)
    unverified = [
        token.strip()
        for token in numbers
        if token.strip() and not any(token.strip() in quote for quote in evidence_quotes)
    ]
    if not numbers:
        suggestions.append("缺少可核实的结果，建议补充数字、产物或他人反馈。")
    follow_up = None
    if not _REFLECTION.search(answer):
        follow_up = "你从这次经历中反思到了什么？还有哪些可以改进？"
    return Feedback(
        grounded=grounded,
        suggestions=suggestions,
        unverified=unverified,
        follow_up=follow_up,
    )


def feedback_for(question: PlanQuestion, answer: str, mode: str, llm=None) -> Feedback:
    if mode == "local" or llm is None:
        if mode == "assisted":
            log_event(logger, "interview.feedback_failed", node="interview", status="failed")
        return local_feedback(question, answer)
    local = local_feedback(question, answer)
    try:
        result = llm.structured(
            Feedback,
            instruction=(
                "评价当前面试回答的表达。只能把直接引用本人证据的内容标为有据，"
                "不得补充事实或预测通过率。最多给一次追问。"
            ),
            text=f"问题：{question.prompt}\n回答：{answer}",
            request_id="interview-feedback",
            private=True,
        )
        grounded = list(local.grounded)
        unverified = list(dict.fromkeys([*local.unverified, *result.unverified]))
        log_event(logger, "interview.feedback_completed", node="interview", status="assisted")
        return Feedback(
            grounded=grounded,
            suggestions=result.suggestions or local.suggestions,
            unverified=unverified,
            follow_up=result.follow_up or local.follow_up,
        )
    except JobPilotError as exc:
        log_event(
            logger,
            "interview.feedback_failed",
            node="interview",
            status="failed",
            error_type=type(exc).__name__,
        )
        return local
