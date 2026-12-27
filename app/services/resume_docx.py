"""Render a frozen resume document to a real .docx file (no HTML renaming)."""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from app.schemas.resume_variant import ResumeDocument

_CN_FONT = "宋体"


def _set_cn_font(run, size: int | None = None) -> None:
    run.font.name = _CN_FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), _CN_FONT)
    if size is not None:
        run.font.size = Pt(size)


def render_docx(document: ResumeDocument) -> bytes:
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = _CN_FONT
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), _CN_FONT)
    normal.font.size = Pt(11)

    for section in sorted(document.sections, key=lambda s: s.order):
        heading = doc.add_heading(section.title, level=1)
        _set_cn_font(heading.runs[0], 15) if heading.runs else None
        for entry in sorted(section.entries, key=lambda e: e.order):
            if entry.hidden:
                continue
            if entry.kind == "skill":
                for bullet in entry.bullets:
                    run = doc.add_paragraph(bullet.text).runs[0]
                    _set_cn_font(run)
                continue
            sub = doc.add_heading(entry.heading, level=2)
            _set_cn_font(sub.runs[0], 13) if sub.runs else None
            meta = " · ".join(entry.protected.values())
            if meta:
                run = doc.add_paragraph(meta).runs[0]
                _set_cn_font(run)
            for bullet in sorted(entry.bullets, key=lambda b: b.order):
                run = doc.add_paragraph(bullet.text, style="List Bullet").runs[0]
                _set_cn_font(run)

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
