"""Deterministic resume-tailoring guards for Chinese resumes.

The number-preservation check is adapted from Resume-Matcher's
``resume_preservation.py`` (Apache-2.0); see ``docs/third-party.md``.  Chinese
quantity words, responsibility escalation and negation-flip detection are
written locally.  Everything here is pure Python: no model, no I/O.

A guard runs on a single ``(original, suggested)`` text pair — the original
resume sentence and a proposed rewrite — and returns a verdict:

* ``pass``               — nothing forbidden was introduced;
* ``block``              — a hard factual boundary was crossed (invented number
  or a technology borrowed from another project), the rewrite must be rejected;
* ``needs_confirmation`` — a semantic change that cannot be verified from the
  source (escalated responsibility or a flipped negation), which the user must
  confirm before it may be finalised.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.utils.resume_files import normalize_text

# --- number tokens -----------------------------------------------------------

# Ported from Resume-Matcher resume_preservation.py (Apache-2.0); the ``¥`` and
# ``￥`` currency symbols are a local extension for RMB amounts.
_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(?P<currency>[$€£¥￥])?(?P<number>\d[\d,]*(?:\.\d+)?)"
    r"(?:\s*(?P<unit>thousand|million|billion|percent|times|ms|gb|mb|tb|万|亿|[kmb%x％]))?"
    r"(?![A-Za-z])",
    re.IGNORECASE,
)

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)"
)

# Chinese quantity words.  Local extension so "3 万 QPS"、"两百人"、"五倍" and
# "百分之二十" count as numbers instead of being silently ignored.
_CN_DIGIT = {
    "零": 0,
    "一": 1,
    "两": 2,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
_CN_UNIT = {"十": 10, "百": 100, "千": 1_000, "万": 10_000, "亿": 100_000_000}
_CN_NUM_RUN = re.compile(r"[零一二两三四五六七八九十百千万亿]+")
_CN_PERCENT = re.compile(r"百分之\s*([零一二两三四五六七八九十百千万亿]+)")
_CN_MULTIPLE = re.compile(r"([零一二两三四五六七八九十百千万亿]+)\s*倍")


def _cn_to_int(chars: str) -> int | None:
    """Convert a run of Chinese numeral characters to an integer, or ``None``."""
    total = 0
    section = 0
    number = 0
    for ch in chars:
        if ch in _CN_DIGIT:
            number = _CN_DIGIT[ch]
        elif ch in _CN_UNIT:
            unit = _CN_UNIT[ch]
            if unit >= 10_000:
                section = (section + number) * unit
                total += section
                section = 0
            else:
                section += (number or 1) * unit
            number = 0
        else:
            return None
    return total + section + number


def _is_date_like_number(text: str, match: re.Match[str]) -> bool:
    """Whether a bare number is a date component.

    English contexts are ported from Resume-Matcher; the ``年月日``/``至今``
    checks are a local extension for Chinese dates (``2025年9月`` / ``2025.09`` /
    ``2025-09``).
    """
    prefix = text[max(0, match.start() - 24) : match.start()].casefold()
    suffix = text[match.end() : min(len(text), match.end() + 16)].casefold()
    if (
        re.search(rf"\b{_MONTH}\s*$", prefix)
        or (
            re.search(r"\b(?:in|since|during|from|until|through|between)\s*$", prefix)
            and re.match(r"^\s*(?:$|[,.;:)])", suffix)
        )
        or re.search(r"\b\d{4}\s*[-–—/]\s*$", prefix)
        or re.match(r"^\s*[-–—/]\s*(?:\d{4}|present|current)\b", suffix)
    ):
        return True
    # Local extension: Chinese date markers.
    if re.match(r"^\s*[年月日]", suffix):
        return True
    if re.match(r"^\s*[./-]\s*(?:\d{1,2}|至今|现在|今)\b", suffix):
        return True
    if re.search(r"[年月][\-–—/~～至]?\s*(?:至今|现在|今)?$", prefix):
        return True
    return False


def _ascii_numeric_claims(text: str) -> Counter[str]:
    text = unicodedata.normalize("NFKC", text)
    claims: Counter[str] = Counter()
    for match in _NUMBER_RE.finditer(text):
        raw_number = match.group("number").replace(",", "")
        unit = (match.group("unit") or "").casefold()
        prefix = text[max(0, match.start() - 16) : match.start()].casefold()
        if re.search(r"(?:python|node(?:\.js)?|java|version|v)\s*$", prefix):
            continue
        if not unit and not match.group("currency") and _is_date_like_number(text, match):
            continue
        try:
            value = Decimal(raw_number)
        except InvalidOperation:
            continue
        scale = {
            "k": 1_000,
            "thousand": 1_000,
            "m": 1_000_000,
            "million": 1_000_000,
            "b": 1_000_000_000,
            "billion": 1_000_000_000,
            "万": 10_000,
            "亿": 100_000_000,
        }.get(unit, 1)
        value *= scale
        normalized = format(value.normalize(), "f")
        kind = (
            match.group("currency")
            or ("%" if unit in {"%", "percent"} else "")
            or ("x" if unit in {"x", "times"} else "")
            or (unit if unit in {"ms", "gb", "mb", "tb"} else "")
        )
        claims[f"{kind}:{normalized}"] += 1
    return claims


def _cn_numeric_claims(text: str) -> Counter[str]:
    """Local Chinese-numeral claims, normalised to the same ``kind:value`` keys."""
    text = unicodedata.normalize("NFKC", text)
    claims: Counter[str] = Counter()
    for match in _CN_PERCENT.finditer(text):
        value = _cn_to_int(match.group(1))
        if value:
            claims[f"%:{value}"] += 1
    for match in _CN_MULTIPLE.finditer(text):
        value = _cn_to_int(match.group(1))
        if value:
            claims[f"x:{value}"] += 1
    for match in _CN_NUM_RUN.finditer(text):
        run = match.group(0)
        # A lone unit char right after a digit belongs to a mixed "3万" number,
        # whose digit part is already counted by the ASCII pass.
        if (
            len(run) == 1
            and run in _CN_UNIT
            and match.start() > 0
            and text[match.start() - 1].isdigit()
        ):
            continue
        value = _cn_to_int(run)
        if value is None or value == 0:
            continue
        # A bare single numeral ("一") is too ambiguous to count as a claim.
        if len(run) == 1 and run not in _CN_UNIT:
            continue
        if 1900 <= value <= 2100:
            continue
        claims[str(value)] += 1
    return claims


def novel_numbers(source: str, candidate: str) -> bool:
    """Return whether ``candidate`` introduces a number absent from ``source``.

    ``2.0%`` and ``20%`` stay distinct because values are compared after
    ``Decimal.normalize()``, and punctuation is never stripped to merge them.
    """
    source_numbers = _ascii_numeric_claims(source) + _cn_numeric_claims(source)
    candidate_numbers = _ascii_numeric_claims(candidate) + _cn_numeric_claims(candidate)
    return any(count > source_numbers[value] for value, count in candidate_numbers.items())


# --- responsibility and negation ---------------------------------------------

_ESCALATION = re.compile(
    r"(?:主导|带领|牵头|独立负责|全权负责|从0到1|从零搭建|独立设计|独立开发|独立实现)"
)
_BASE_RESPONSIBILITY = re.compile(r"(?:参与|协助|配合|辅助|支持|跟进|了解|接触)")

_NEGATION = re.compile(r"未(?!来|成年|婚|知|完待续)|没有|尚未|未曾|未能|无法|暂无|不涉及|不具备")


def escalated_responsibility(source: str, candidate: str) -> bool:
    """``参与``/``协助`` upgraded to ``主导``/``独立负责`` in the rewrite."""
    source_norm = normalize_text(source)
    candidate_norm = normalize_text(candidate)
    if _BASE_RESPONSIBILITY.search(source_norm) and _ESCALATION.search(candidate_norm):
        # Escalation is only meaningful when the rewrite drops the base marker.
        if _BASE_RESPONSIBILITY.search(candidate_norm) is None:
            return True
    return False


def negation_flipped(source: str, candidate: str) -> bool:
    """A negation marker removed (or added) by the rewrite."""
    source_neg = bool(_NEGATION.search(source))
    candidate_neg = bool(_NEGATION.search(candidate))
    return source_neg != candidate_neg


# --- composite ---------------------------------------------------------------


@dataclass(frozen=True)
class GuardResult:
    verdict: str  # "pass" | "block" | "needs_confirmation"
    reasons: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.verdict == "pass"


def guard_text(original: str, suggested: str) -> GuardResult:
    """Run every deterministic guard over one original/rewrite pair."""
    reasons: list[str] = []
    if novel_numbers(original, suggested):
        reasons.append("新增了原文没有的数字或指标")
    new_terms = novel_terms(original, suggested)
    if new_terms:
        reasons.append(f"新增了原文未出现的术语：{'、'.join(sorted(new_terms))}")
    if reasons:
        return GuardResult("block", tuple(reasons))
    if escalated_responsibility(original, suggested):
        reasons.append("责任描述由「参与/协助」升级为「主导/独立负责」，请核实")
    if negation_flipped(original, suggested):
        reasons.append("否定语义发生反转，请核实")
    if reasons:
        return GuardResult("needs_confirmation", tuple(reasons))
    return GuardResult("pass")


def novel_terms(original: str, suggested: str) -> set[str]:
    """Latin terms the rewrite added that the source never mentioned.

    Reuses the existing ``_unverified_terms`` so ``C++``/``C#``/``.NET`` keep
    their ``+``/``#`` separators and are never merged by punctuation stripping.
    """
    placeholder = re.compile(r"\[待补充[^\]]*\]")
    latin_term = re.compile(r"[a-zA-Z][a-zA-Z0-9]*(?:[._-][a-zA-Z0-9]+)*(?:\+\+|#)?")

    def terms(text: str) -> set[str]:
        content = unicodedata.normalize("NFKC", placeholder.sub("", text))
        return {word.casefold() for word in latin_term.findall(content)}

    return terms(suggested) - terms(original)
