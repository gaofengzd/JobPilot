"""Deterministic preference checks and evidence-based preparation."""

import re
from datetime import date

from app.schemas.common import EvidenceRef
from app.schemas.report import FinalReport
from app.schemas.workbench import (
    ConditionResult,
    InterviewCard,
    InterviewQuestion,
    Preferences,
    Preparation,
)
from app.utils.resume_files import mentions_term

BULLET = re.compile(r"^(?:[-•*#]+\s*|\d+\s*[、.．)）]\s*)*")
CITY = re.compile(r"^(?:工作地点|地点|城市|location)\s*[:：]\s*(.+)$", re.I)
CLAUSE = re.compile(r"[^，,；;。！？!?]+")
DAYS = re.compile(
    r"(?:每周|一周)\s*(?:需|须)?\s*(?:至少|不少于|最少)?\s*"
    r"(?:到岗|出勤|实习|工作)?\s*(?:至少|不少于|最少)?\s*"
    r"([1-7])\s*(?:[-~～至到—]\s*([1-7])\s*)?天"
)
MONTHS = re.compile(
    r"(?:实习(?:期|时长)?|持续)\s*[:：]?\s*(?:至少|不少于|最少)?\s*"
    r"([1-9]\d?)\s*(?:[-~～至到—]\s*([1-9]\d?)\s*)?(?:个)?月"
)
LATEST = re.compile(r"(?:最晚到岗|到岗截止)\s*[:：]?\s*(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?")
OPTIONAL = re.compile(r"可选|优先|建议|最好|可协商|最多|不超过|至多|以内|以下|无需|不要求")
DETACHED_OPTIONAL = re.compile(r"(?:亦可|可商议|可协商|优先|优先考虑|为佳|更佳|不限)[。.]?")
FLEXIBLE_CITY = re.compile(r"remote|hybrid|远程|混合办公|不限|待定|多地|面议|灵活|就近", re.I)
CITY_ALIASES = {
    "beijing": "北京",
    "shanghai": "上海",
    "guangzhou": "广州",
    "shenzhen": "深圳",
    "hangzhou": "杭州",
    "nanjing": "南京",
    "chengdu": "成都",
    "wuhan": "武汉",
    "suzhou": "苏州",
    "tianjin": "天津",
    "chongqing": "重庆",
    "xi'an": "西安",
}


def _dated(match):
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return None


def _minimum(match):
    minimum, maximum = match.groups()
    return int(minimum) if maximum is None or int(minimum) <= int(maximum) else None


def _city_name(text):
    name = text.strip().removesuffix("市").casefold()
    if name in CITY_ALIASES:
        return CITY_ALIASES[name]
    for canonical in CITY_ALIASES.values():
        if name.startswith(canonical):
            return canonical
    return name


def _city_pieces(value: str) -> list[str]:
    return [piece.strip() for piece in re.split(r"[,，、/|或]", value.casefold()) if piece.strip()]


def _city_status(value, preferred):
    if FLEXIBLE_CITY.search(value) or OPTIONAL.search(value):
        return None
    desired = _city_name(preferred)
    pieces = _city_pieces(value)
    if not pieces:
        return None
    names = [_city_name(piece) for piece in pieces]
    if desired in names or any(
        piece.startswith(desired + "市")
        or (len(desired) >= 2 and not desired.isascii() and piece.startswith(desired))
        for piece in pieces
    ):
        return True
    if all(name in CITY_ALIASES.values() for name in names):
        return False
    return None


def _city_key(value: str) -> tuple[str, ...]:
    pieces = _city_pieces(value)
    if not pieces:
        return (value.strip().casefold(),)
    return tuple(sorted({_city_name(piece) for piece in pieces}))


def _clauses(line):
    parts = []
    for match in CLAUSE.finditer(line):
        if not match[0].strip():
            continue
        if parts and DETACHED_OPTIONAL.fullmatch(match[0].strip()):
            parts[-1] = (parts[-1][0], match.end())
        else:
            parts.append(match.span())
    return [BULLET.sub("", line[start:end].strip()).strip() for start, end in parts]


def _evidence(index, line, quote):
    return EvidenceRef(source_id=f"job:{index}", quote=quote, locator=f"line:{line}")


def _city_observations(clauses, preferred, index, line):
    for position, clause in enumerate(clauses):
        match = CITY.fullmatch(clause)
        if not match:
            continue
        values = [match[1]]
        quotes = [clause]
        for following in clauses[position + 1 :]:
            if CITY.fullmatch(following):
                break
            if _city_name(following) not in (*CITY_ALIASES.values(), _city_name(preferred)):
                if not FLEXIBLE_CITY.search(following):
                    break
            values.append(following)
            quotes.append(following)
        city = "，".join(values)
        status = _city_status(city, preferred)
        key = _city_key(city) if status is not None else city
        yield key, status, [_evidence(index, line, q) for q in quotes]


def _hard_observations(clauses, pattern, parse, agrees, expected, index, line):
    for clause in clauses:
        if OPTIONAL.search(clause) or DETACHED_OPTIONAL.search(clause):
            continue
        for match in pattern.finditer(clause):
            actual = parse(match)
            outcome = agrees(actual, expected) if actual is not None else None
            yield actual, outcome, [_evidence(index, line, clause)]


def compare_conditions(text: str, preferences: Preferences, index: int) -> list[ConditionResult]:
    checks = [
        ("city", preferences.city, CITY, None, None, "工作城市"),
        (
            "days_per_week",
            preferences.days_per_week,
            DAYS,
            _minimum,
            lambda jd, mine: mine >= jd,
            "每周到岗",
        ),
        ("months", preferences.months, MONTHS, _minimum, lambda jd, mine: mine >= jd, "实习时长"),
        (
            "available_from",
            preferences.available_from,
            LATEST,
            _dated,
            lambda jd, mine: mine <= jd,
            "最晚到岗日期",
        ),
    ]
    if all(expected is None for _, expected, *_ in checks):
        return []
    lines = [_clauses(line) for line in text.splitlines()]
    result = []
    for key, expected, pattern, parse, agrees, label in checks:
        if expected is None:
            continue
        observations = []
        for line, clauses in enumerate(lines, 1):
            if key == "city":
                observations.extend(_city_observations(clauses, expected, index, line))
            else:
                observations.extend(
                    _hard_observations(clauses, pattern, parse, agrees, expected, index, line)
                )
        unique_values = {value for value, *_ in observations}
        outcome = observations[0][1] if len(unique_values) == 1 else None
        evidence = {
            (item.locator, item.quote): item for _, _, refs in observations for item in refs
        }
        refs = list(evidence.values())
        result.append(
            ConditionResult(
                key=key,
                status="fit" if outcome is True else "conflict" if outcome is False else "unknown",
                detail=(
                    f"{label}符合你的设置"
                    if outcome is True
                    else f"{label}与你的设置有冲突"
                    if outcome is False
                    else f"请确认{label}，JD 未给出明确的单一条件"
                ),
                evidence=refs[0] if refs else None,
                additional_evidence=refs[1:],
            )
        )
    return result


def prepare_application(report: FinalReport, index: int, conditions: list[ConditionResult]):
    job = next(item for item in report.job_profiles if item.job_index == index)
    match = next(item for item in report.match_results if item.job_index == index)
    terms = list(dict.fromkeys(match.matched_required_skills + match.matched_preferred_skills))
    relevant = []
    supported = []
    candidate = report.candidate_profile
    for term in terms:
        if candidate and any(mentions_term(item.quote, term) for item in candidate.evidence):
            supported.append(term)
    if candidate:
        relevant = [
            item
            for item in candidate.evidence
            if any(mentions_term(item.quote, term) for term in supported)
        ][:2]
    gaps = sorted(report.job_gaps.get(index, []), key=lambda item: item.priority)[:2]
    questions = [check.detail for check in conditions if check.status != "fit"]
    intro = f"您好，我想申请{job.title}。"
    if supported:
        intro += f"我的简历中有{'、'.join(supported[:3])}相关经历或技能记录。"
    intro += "希望进一步了解岗位职责和实习安排。"
    return Preparation(
        job_title=job.title,
        source=job.source_url,
        resume_evidence=relevant,
        priority_gaps=gaps,
        questions=questions,
        intro=intro,
    )


def prepare_interview(report: FinalReport, index: int) -> InterviewCard:
    job = next(item for item in report.job_profiles if item.job_index == index)
    match = next(item for item in report.match_results if item.job_index == index)
    candidate = report.candidate_profile
    quotes = candidate.evidence if candidate else []
    questions = []
    matched = list(dict.fromkeys(match.matched_required_skills + match.matched_preferred_skills))
    for skill in matched:
        evidence = [item for item in quotes if mentions_term(item.quote, skill)][:1]
        if not evidence:
            continue
        jd = [item for item in job.evidence if mentions_term(item.quote, skill)][:1]
        questions.append(
            InterviewQuestion(
                question=f"请用简历中的一个例子，说明你怎样使用 {skill} 解决问题。",
                outline=[
                    "说明项目目标、你负责的环节以及当时的约束。",
                    f"解释如何使用 {skill}，以及为什么选这个方案。",
                    "描述如何验证结果。只填写自己能核实的测试、产物或数据。",
                ],
                resume_evidence=evidence,
                jd_evidence=jd,
            )
        )
        if len(questions) == 2:
            break

    gaps = sorted(report.job_gaps.get(index, []), key=lambda item: item.priority)
    if gaps:
        gap = gaps[0]
        questions.append(
            InterviewQuestion(
                question=f"岗位涉及 {gap.skill}。如果入职后要完成相关任务，你会如何准备？",
                outline=[
                    "说明目前的真实掌握程度。",
                    "提出一个最小练习和预期产出。",
                    "说明如何验证练习完成，以及遇到问题时如何查证。",
                ],
                jd_evidence=gap.jd_evidence,
                needs_personal_example=True,
            )
        )
    if not questions:
        questions.append(
            InterviewQuestion(
                question="请选一个与你申请岗位最相关的真实项目，说明你的贡献。",
                outline=["从自己的经历中选择例子。", "说明个人任务、关键方法和可验证结果。"],
                jd_evidence=job.evidence[:1],
                needs_personal_example=True,
            )
        )
    return InterviewCard(job_title=job.title, questions=questions)
