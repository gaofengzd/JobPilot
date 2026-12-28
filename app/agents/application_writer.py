"""Opt-in GLM polishing for application materials (R11.7).

The model only rewrites already-confirmed, sendable facts into a channel.  Each
result is re-checked against R09 protection rules, length bounds and question
coverage; on any failure the caller falls back to the local template.  Contact
details, the sign-off, and salary/start-date/work-permit commitments are never
sent to the model — those come from locally confirmed answers.
"""

from __future__ import annotations

import logging

from pydantic import Field

from app.business.application_writer import WriterContext, build_bodies
from app.business.resume_guard import guard_text
from app.core.exceptions import JobPilotError
from app.core.logging import log_event
from app.schemas.common import Contract, NonEmptyText

logger = logging.getLogger("jobpilot")

_LENGTH_BOUNDS = {"greeting": (60, 160), "cover_letter": (180, 500), "email": (40, 2000)}


class _PolishDraft(Contract):
    text: NonEmptyText = Field(max_length=5000)
    needs_confirmation: list[NonEmptyText] = Field(default_factory=list, max_length=5)


class ApplicationWriter:
    def __init__(self, llm=None) -> None:
        self.llm = llm

    def polish(
        self, channel: str, ctx: WriterContext, *, request_id: str, fallback_ctx=None
    ) -> list[tuple[str, list[str]]]:
        """Return polished bodies, or the local template when no model or failure."""
        self.last_used_model = False
        local_ctx = fallback_ctx or ctx
        if self.llm is None:
            return build_bodies(channel, local_ctx)
        source = "\n".join(ctx.fact_texts)
        try:
            if channel == "qa":
                return self._polish_qa(ctx, request_id, local_ctx)
            draft = self.llm.structured(
                _PolishDraft,
                instruction=_instruction(channel, ctx),
                text=f"岗位：{ctx.target_name}\n已确认事实：\n{source}",
                request_id=request_id,
                private=True,
            )
        except JobPilotError:
            log_event(
                logger,
                "kit.polish.failed",
                level=logging.WARNING,
                request_id=request_id,
                node="application_writer",
                status="failed",
                error_type="model",
            )
            return build_bodies(channel, local_ctx)
        if not self._acceptable(channel, source, draft.text):
            log_event(
                logger,
                "kit.polish.rejected",
                request_id=request_id,
                node="application_writer",
                status="rejected",
            )
            return build_bodies(channel, local_ctx)
        self.last_used_model = True
        return [(draft.text, list(draft.needs_confirmation))]

    def _polish_qa(
        self, ctx: WriterContext, request_id: str, local_ctx: WriterContext
    ) -> list[tuple[str, list[str]]]:
        out: list[tuple[str, list[str]]] = []
        for question in ctx.questions:
            answer = ctx.answers.get(question)
            if not answer:
                out.append(
                    (f"问：{question}\n答：请本人补充后填写。", [f"请补充「{question}」的确认回答"])
                )
                continue
            try:
                draft = self.llm.structured(
                    _PolishDraft,
                    instruction=_qa_instruction(),
                    text=f"问题：{question}\n已确认回答：{answer}",
                    request_id=request_id,
                    private=True,
                )
            except JobPilotError:
                out.append((f"问：{question}\n答：{answer}", []))
                continue
            if guard_text(answer, draft.text).verdict == "block":
                out.append((f"问：{question}\n答：{answer}", []))
                continue
            self.last_used_model = True
            out.append((f"问：{question}\n答：{draft.text}", list(draft.needs_confirmation)))
        return out

    @staticmethod
    def _acceptable(channel: str, source: str, text: str) -> bool:
        if guard_text(source, text).verdict == "block":
            return False
        lo, hi = _LENGTH_BOUNDS.get(channel, (1, 5000))
        return lo <= len(text) <= hi


def _instruction(channel: str, ctx: WriterContext) -> str:
    labels = {
        "greeting": "招呼语",
        "email": "申请邮件正文（不含主题与落款）",
        "cover_letter": "求职信",
    }
    return f"""
你是求职沟通文案助手，为岗位「{ctx.target_name}」写一段{labels[channel]}。
规则：
1. 只使用下方「已确认事实」中的内容，不得新增数字、百分比、技能、公司、职责或承诺。
2. 使用简体中文，保持礼貌、具体、克制，不夸大。
3. 不编造薪资、到岗时间、工作许可或任何未经确认的承诺。
4. 直接输出正文文本，不要加标题、署名或解释。
""".strip()


def _qa_instruction() -> str:
    return """
你是求职问答助手。基于「已确认回答」润色一个申请问题答案。
规则：
1. 不新增任何事实、数字或承诺；只改写表达，不改含义。
2. 使用简体中文，简洁自然。
3. 只输出答案正文。
""".strip()
