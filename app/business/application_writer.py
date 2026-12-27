"""Deterministic application material templates (R11.6).

All bodies are assembled locally from confirmed facts and confirmed answers.
No model is called here; contact details and the sign-off are appended by the
caller from locally stored values only.  Word-count targets are product
guidance, never claims about a platform's real limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field

GREETING_MIN = 60
GREETING_MAX = 120
COVER_MIN = 200
COVER_MAX = 400


@dataclass
class WriterContext:
    job_title: str
    company: str | None = None
    source_url: str | None = None
    fact_texts: list[str] = field(default_factory=list)
    answers: dict[str, str] = field(default_factory=dict)
    questions: list[str] = field(default_factory=list)

    @property
    def target_name(self) -> str:
        if self.company:
            return f"{self.company}的{self.job_title or '岗位'}"
        return self.job_title or "该岗位"


def _relevant_experience(ctx: WriterContext) -> str | None:
    return ctx.fact_texts[0] if ctx.fact_texts else None


def greeting(ctx: WriterContext) -> tuple[str, list[str]]:
    missing: list[str] = []
    if not ctx.job_title.strip():
        missing.append("请补充明确的岗位名称")
        return "", missing
    experience = _relevant_experience(ctx)
    if not experience:
        missing.append("请补充一条与岗位相关的经历")
    base = f"您好，我对{ctx.target_name}很感兴趣。"
    if experience:
        base += f"我有{experience}的相关经历，与岗位要求较为契合。"
    base += "希望能进一步了解职责和安排，期待沟通。"
    if len(base) < GREETING_MIN:
        base += "如有需要，我可以提供简历和作品链接。"
    return base, missing


def email(ctx: WriterContext) -> tuple[str, list[str]]:
    missing: list[str] = []
    if not ctx.job_title.strip():
        missing.append("请补充明确的岗位名称")
    experience = _relevant_experience(ctx)
    if not experience:
        missing.append("请补充一条与岗位相关的经历")
    subject = f"应聘{ctx.job_title or '岗位'}"
    greeting_line = f"{ctx.company}，您好：" if ctx.company else "您好："
    body = f"主题：{subject}\n\n{greeting_line}\n我想申请{ctx.target_name}。"
    if experience:
        body += f"我的相关经历是：{experience}。"
    body += "\n简历已作为附件随邮件发送，请查收。期待您的回复，谢谢。"
    body += "\n\n此致\n敬礼"
    return body, missing


def cover_letter(ctx: WriterContext) -> tuple[str, list[str]]:
    missing: list[str] = []
    if not ctx.job_title.strip():
        missing.append("请补充明确的岗位名称")
    experience = _relevant_experience(ctx)
    if not experience:
        missing.append("请补充一条与岗位相关的经历")
    parts = [
        f"我申请{ctx.target_name}，主要动机是岗位方向与我的经历和职业规划一致。",
    ]
    if experience:
        parts.append(f"事实依据：我有{experience}的经历，能够较快上手相关工作。")
    else:
        parts.append("事实依据：请补充一条与岗位相关的经历作为依据。")
    parts.append("期待与您进一步沟通，我可以根据安排提供补充材料或参加面试。")
    body = "".join(parts)
    if len(body) < COVER_MIN:
        body += "再次感谢您抽出时间阅读我的申请。"
    return body, missing


def qa_items(ctx: WriterContext) -> list[tuple[str, list[str]]]:
    """One entry per user-pasted question: answer from confirmed replies, else gap."""
    out: list[tuple[str, list[str]]] = []
    for question in ctx.questions:
        answer = ctx.answers.get(question)
        if answer:
            out.append((f"问：{question}\n答：{answer}", []))
        else:
            out.append(
                (f"问：{question}\n答：请本人补充后填写。", [f"请补充「{question}」的确认回答"])
            )
    return out


def build_bodies(channel: str, ctx: WriterContext) -> list[tuple[str, list[str]]]:
    if channel == "greeting":
        body, missing = greeting(ctx)
        return [(body, missing)]
    if channel == "email":
        body, missing = email(ctx)
        return [(body, missing)]
    if channel == "cover_letter":
        body, missing = cover_letter(ctx)
        return [(body, missing)]
    if channel == "qa":
        return qa_items(ctx)
    return []
