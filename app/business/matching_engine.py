"""Deterministic CandidateProfile and JobProfile matching."""

import logging
import math
import re
import unicodedata
from collections.abc import Iterable
from itertools import chain

from app.business.education import COURSE_LABEL
from app.core.exceptions import MatchCalculationError
from app.core.logging import log_event
from app.schemas.candidate import CandidateProfile, Project
from app.schemas.job import JobProfile
from app.schemas.match import MatchResult, ScoreDimension, ScoreExplanation
from app.services.embedding import BGEEmbeddingClient, EmbeddingClient
from app.utils.resume_files import collapse_skill_separators

REQUIRED_WEIGHT = 0.5
PREFERRED_WEIGHT = 0.2
PROJECT_WEIGHT = 0.3
SCORE_VERSION = "1.1"
SOURCE_RECOVERY_TERMS = ("Python", "机器学习", "大模型", "智能体")
logger = logging.getLogger("jobpilot")

SKILL_ALIASES = {
    "agent": "agent",
    "machine learning": "机器学习",
    "智能体": "agent",
    "js": "javascript",
    "javascript": "javascript",
    "k8s": "kubernetes",
    "kubernetes": "kubernetes",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "py": "python",
    "python 3": "python",
    "python3": "python",
    "scikit learn": "scikit-learn",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "ts": "typescript",
    "typescript": "typescript",
}

# Search only text already approved by resume grounding. Keep Latin word and
# language-symbol boundaries, and skip clauses describing plans or absences.
_SKILL_CLAUSES = re.compile(r"[,，;；。！？!\n]+")
_NO_SKILL_CLAUSE = re.compile(
    r"不熟悉|不了解|不会|没有使用|未(?:曾)?(?:使用|掌握|接触|学习)|"
    r"计划学习|准备学习|希望学习|有待学习|待学习|\b(?:never used|without|"
    r"unfamiliar with|no experience (?:with|in)|plan to learn|"
    r"(?:not|haven't) (?:yet )?(?:used|learned|familiar))\b",
    re.I,
)
_INTRODUCTORY_REQUIREMENT = re.compile(
    r"初步了解|(?:基础|基本)(?:知识|概念)|入门|^\s*(?:\d+[.)、）]\s*)?了解|"
    r"\b(?:basic knowledge|basic understanding|introductory)\b",
    re.I,
)
_PRACTICAL_REQUIREMENT = re.compile(
    r"熟练|精通|经验|实战|实践|独立完成|\b(?:experience|proficient|hands-on)\b",
    re.I,
)


class MatchingEngine:
    def __init__(self, embedding: EmbeddingClient | None = None) -> None:
        self.embedding = embedding or BGEEmbeddingClient()

    def match(self, candidate: CandidateProfile, job: JobProfile) -> MatchResult:
        candidate_skills = candidate_skill_evidence(
            candidate,
            chain(job.required_skills, job.preferred_skills),
            introductory=introductory_skill_keys(job),
        )
        required = _deduplicate_requirements(job.required_skills)
        preferred = _deduplicate_requirements(job.preferred_skills)
        overlap = {canonical for _, canonical in required} & {
            canonical for _, canonical in preferred
        }
        if overlap:
            raise MatchCalculationError(
                "Required and preferred skills overlap after alias normalization."
            )

        matched_required, missing_required, required_evidence = _partition_skills(
            required, candidate_skills, "required"
        )
        matched_preferred, missing_preferred, preferred_evidence = _partition_skills(
            preferred, candidate_skills, "preferred"
        )
        required_coverage = _coverage(matched_required, missing_required)
        preferred_coverage = _coverage(matched_preferred, missing_preferred)

        similarity, similarity_available, project_evidence = self._project_similarity(
            candidate.projects, job.responsibilities
        )
        dimensions: list[tuple[float, float]] = []
        if required:
            dimensions.append((REQUIRED_WEIGHT, required_coverage))
        if preferred:
            dimensions.append((PREFERRED_WEIGHT, preferred_coverage))
        if similarity_available:
            dimensions.append((PROJECT_WEIGHT, similarity))
        score = _weighted_score(dimensions)
        if score is None:
            log_event(
                logger,
                "match.insufficient_evidence",
                node="calculate_matches",
                job_index=job.job_index,
                status="unavailable",
            )
        score_evidence = _score_evidence(
            score,
            required_available=bool(required),
            preferred_available=bool(preferred),
            project_available=similarity_available,
        )

        return MatchResult(
            job_index=job.job_index,
            matched_required_skills=matched_required,
            missing_required_skills=missing_required,
            matched_preferred_skills=matched_preferred,
            missing_preferred_skills=missing_preferred,
            required_skill_coverage=required_coverage,
            preferred_skill_coverage=preferred_coverage,
            project_similarity=similarity,
            project_similarity_available=similarity_available,
            evidence=(required_evidence + preferred_evidence + project_evidence + score_evidence),
            score=score,
            score_version=SCORE_VERSION,
        )

    def _project_similarity(
        self,
        projects: list[Project],
        responsibilities: list[str],
    ) -> tuple[float, bool, list[str]]:
        if not projects or not responsibilities:
            return 0.0, False, []
        project_texts = [_project_text(project) for project in projects]
        texts = project_texts + responsibilities
        vectors = self.embedding.embed_documents(texts)
        _validate_vectors(vectors, expected_count=len(texts))
        project_vectors = vectors[: len(projects)]
        responsibility_vectors = vectors[len(projects) :]

        best_similarity = -1.0
        best_pair = (0, 0)
        for project_index, project_vector in enumerate(project_vectors):
            for responsibility_index, responsibility_vector in enumerate(responsibility_vectors):
                similarity = _cosine(project_vector, responsibility_vector)
                if similarity > best_similarity:
                    best_similarity = similarity
                    best_pair = (project_index, responsibility_index)
        similarity = round(min(1.0, max(0.0, best_similarity)), 6)
        project = projects[best_pair[0]]
        responsibility = responsibilities[best_pair[1]]
        evidence = [
            "project similarity: "
            f"'{project.name}' <-> '{responsibility}' "
            f"= {similarity:.6f} ({self.embedding.model_id})"
        ]
        return similarity, True, evidence


def normalize_skill(skill: str) -> str:
    normalized = unicodedata.normalize("NFKC", skill).strip().casefold()
    normalized = re.sub(r"[_.]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return SKILL_ALIASES.get(normalized, normalized)


def match_key(skill: str) -> str:
    """Return the key that decides two skills denote the same skill.

    Aliases are resolved first so ``k8s`` still meets ``kubernetes``, then word
    separators collapse so an OCR artifact such as ``Pos tman`` still meets
    ``Postman``.  The original spelling is preserved for display and evidence.
    """
    return collapse_skill_separators(normalize_skill(skill))


def candidate_skill_evidence(
    candidate: CandidateProfile,
    requirements: Iterable[str],
    *,
    introductory: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Resolve each requested skill to the candidate's own grounded wording."""
    index: dict[str, str] = {}
    technologies = chain.from_iterable(
        item.technologies for item in chain(candidate.projects, candidate.experiences)
    )
    for skill in chain(candidate.skills, technologies):
        if not _NO_SKILL_CLAUSE.search(skill):
            index.setdefault(match_key(skill), skill)
    clauses = _candidate_skill_clauses(candidate)
    coursework = [
        ref.quote
        for ref in candidate.evidence
        if ref.source_id.startswith("resume:") and COURSE_LABEL.match(ref.quote.lstrip("-*• "))
    ]
    for requirement in requirements:
        canonical = match_key(requirement)
        if canonical not in index:
            found = _skill_in_clauses(requirement, canonical, clauses)
            if found is None and canonical in introductory:
                found = _skill_in_clauses(requirement, canonical, coursework)
            if found is not None:
                index[canonical] = found
    return index


def requirement_depth(clause: str) -> str | None:
    if _PRACTICAL_REQUIREMENT.search(clause):
        return "practice"
    if _INTRODUCTORY_REQUIREMENT.search(clause):
        return "introductory"
    return None


def introductory_skill_keys(job: JobProfile) -> frozenset[str]:
    """Coursework may support basics only when an explicit requirement says so."""
    keys = set()
    for skill in job.required_skills:
        pattern = skill_pattern(unicodedata.normalize("NFKC", skill))
        quotes = [
            ref.quote
            for ref in job.evidence
            if pattern.search(unicodedata.normalize("NFKC", ref.quote))
        ]
        depths = {requirement_depth(quote) for quote in quotes}
        if "introductory" in depths and "practice" not in depths:
            keys.add(match_key(skill))
    return frozenset(keys)


def _candidate_skill_clauses(candidate: CandidateProfile) -> list[str]:
    sources = [*candidate.skills]
    for item in chain(candidate.projects, candidate.experiences):
        sources.extend((item.description, *item.technologies, *item.achievements))
    return list(
        dict.fromkeys(
            clause.strip()
            for text in sources
            for clause in _SKILL_CLAUSES.split(text)
            if clause.strip() and not _NO_SKILL_CLAUSE.search(clause)
        )
    )


def skill_pattern(term: str) -> re.Pattern[str]:
    """Match an atomic skill without treating JavaScript or C++ as Java or C."""
    words = re.split(r"[\s_.-]+", term.strip().strip("."))
    pattern = r"[\s_.-]+".join(re.escape(word) for word in words)
    if term.startswith("."):
        pattern = r"\." + pattern
    if term and term[0].isascii():
        pattern = r"(?<![a-z0-9+#])" + pattern
    if term and term[-1].isascii():
        pattern += r"(?![a-z0-9+#])"
    return re.compile(pattern, re.I | re.ASCII)


def _skill_in_clauses(original: str, canonical: str, clauses: list[str]) -> str | None:
    if len(canonical) < 3:
        return None
    aliases = (
        alias for alias in SKILL_ALIASES if match_key(alias) == canonical and len(alias) >= 3
    )
    for term in dict.fromkeys((unicodedata.normalize("NFKC", original), *aliases)):
        pattern = skill_pattern(term)
        for clause in clauses:
            if pattern.search(unicodedata.normalize("NFKC", clause)):
                return clause
    return None


def _deduplicate_requirements(skills: list[str]) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    seen: set[str] = set()
    for skill in skills:
        canonical = match_key(skill)
        if canonical not in seen:
            result.append((skill, canonical))
            seen.add(canonical)
    return result


def _partition_skills(
    requirements: list[tuple[str, str]],
    candidate_skills: dict[str, str],
    kind: str,
) -> tuple[list[str], list[str], list[str]]:
    matched: list[str] = []
    missing: list[str] = []
    evidence: list[str] = []
    for original, canonical in requirements:
        candidate_original = candidate_skills.get(canonical)
        if candidate_original is None:
            missing.append(original)
            continue
        matched.append(original)
        evidence.append(
            f"{kind} skill '{original}' matched candidate skill "
            f"'{candidate_original}' (canonical: '{canonical}')"
        )
    return matched, missing, evidence


def _coverage(matched: list[str], missing: list[str]) -> float:
    total = len(matched) + len(missing)
    return len(matched) / total if total else 0.0


def _project_text(project: Project) -> str:
    return " ".join(
        [project.name, project.description, *project.technologies, *project.achievements]
    )


def _validate_vectors(vectors: list[list[float]], *, expected_count: int) -> None:
    if len(vectors) != expected_count or not vectors:
        raise MatchCalculationError("Embedding client returned an unexpected vector count.")
    dimensions = len(vectors[0])
    if dimensions == 0 or any(len(vector) != dimensions for vector in vectors):
        raise MatchCalculationError("Embedding client returned inconsistent dimensions.")
    if any(not math.isfinite(value) for vector in vectors for value in vector):
        raise MatchCalculationError("Embedding client returned non-finite values.")


def _cosine(left: list[float], right: list[float]) -> float:
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _score_evidence(
    score: float | None,
    *,
    required_available: bool,
    preferred_available: bool,
    project_available: bool,
) -> list[str]:
    if score is None:
        return []
    available = [
        name
        for name, included in (
            (f"required:{REQUIRED_WEIGHT}", required_available),
            (f"preferred:{PREFERRED_WEIGHT}", preferred_available),
            (f"project:{PROJECT_WEIGHT}", project_available),
        )
        if included
    ]
    return [f"score {SCORE_VERSION}: {score:.2f}/100; available weights: " + ", ".join(available)]


def _weighted_score(dimensions: list[tuple[float, float]]) -> float | None:
    if not dimensions:
        return None
    total_weight = sum(weight for weight, _ in dimensions)
    score = 100 * sum(weight * value for weight, value in dimensions) / total_weight
    return round(score, 2)


class EvidenceMatchingEngine(MatchingEngine):
    """Versioned scoring for new runs. Qualifications stay outside the score."""

    weights = {"必需技能": 35, "加分技能": 10, "职责相关性": 30, "技能实践": 15, "相关经历": 10}

    def _project_similarity(self, projects, responsibilities):
        if not projects or not responsibilities:
            return 0.0, False, []
        texts = [_project_text(p) for p in projects] + responsibilities
        vectors = self.embedding.embed_documents(texts)
        _validate_vectors(vectors, expected_count=len(texts))
        best = []
        evidence = []
        for duty, vector in zip(responsibilities, vectors[len(projects) :], strict=True):
            value, index = max(
                (_cosine(vector, project), i) for i, project in enumerate(vectors[: len(projects)])
            )
            best.append(min(1.0, max(0.0, value)))
            evidence.append(
                f"职责「{duty}」最相关项目「{projects[index].name}」"
                f" {best[-1]:.3f} ({self.embedding.model_id})"
            )
        return round(sum(best) / len(best), 6), True, evidence

    def match(self, candidate: CandidateProfile, job: JobProfile) -> MatchResult:
        base = super().match(candidate, job)
        required = base.matched_required_skills + base.missing_required_skills
        preferred = base.matched_preferred_skills + base.missing_preferred_skills
        skills = required + preferred
        projects = candidate_skill_evidence(CandidateProfile(projects=candidate.projects), skills)
        experience = candidate_skill_evidence(
            CandidateProfile(experiences=candidate.experiences), skills
        )
        matched = set(base.matched_required_skills + base.matched_preferred_skills)
        levels = {}
        for name in skills:
            key = match_key(name)
            levels[name] = (
                "经历佐证"
                if key in experience
                else "项目佐证"
                if key in projects
                else "技能或课程提及"
                if name in matched
                else "未见证据"
            )
        components = {}
        if required:
            components["必需技能"] = base.required_skill_coverage
        if preferred:
            components["加分技能"] = base.preferred_skill_coverage
        if base.project_similarity_available:
            components["职责相关性"] = base.project_similarity
        if skills and (candidate.projects or candidate.experiences):
            components["技能实践"] = sum(
                level in {"经历佐证", "项目佐证"} for level in levels.values()
            ) / len(skills)
        if skills and candidate.experiences:
            components["相关经历"] = sum(level == "经历佐证" for level in levels.values()) / len(
                skills
            )
        dimensions = [(self.weights[name], value) for name, value in components.items()]
        score = _weighted_score(dimensions)
        available = sum(w for w, _ in dimensions)
        level = (
            "较完整"
            if available >= 75
            else "部分"
            if available >= 45
            else "有限"
            if available
            else "不足"
        )
        evidence = [s for s in base.evidence if not s.startswith("score ")]
        evidence.append(f"评分 1.3 · 可用权重 {available}/100，缺失维度不计分。硬条件单独核对。")
        if available:
            evidence.extend(
                f"{name} {value:.1%} × 实际权重 {self.weights[name] / available:.1%}"
                for name, value in components.items()
            )
        log_event(
            logger,
            "match.scored",
            node="calculate_matches",
            job_index=job.job_index,
            status="success" if available else "unavailable",
            item_count=len(components),
        )
        return MatchResult.model_validate(
            {
                **base.model_dump(),
                "score_version": "1.3",
                "score": score,
                "evidence": evidence,
                "score_components": components,
                "skill_levels": levels,
                "information_level": level,
                "score_explanation": _score_explanation(components, available, level),
            }
        )


def _score_explanation(components, available: int, information_level: str) -> ScoreExplanation:
    weights = EvidenceMatchingEngine.weights
    missing = {
        "必需技能": "JD 未列出必需技能",
        "加分技能": "JD 未列出加分技能",
        "职责相关性": "缺少简历项目或 JD 职责",
        "技能实践": "缺少技能要求或项目/经历",
        "相关经历": "缺少技能要求或相关经历",
    }
    dimensions = []
    for name, configured in weights.items():
        value = components.get(name)
        actual = configured / available if value is not None and available else None
        dimensions.append(
            ScoreDimension(
                name=name,
                configured_weight=configured,
                available=value is not None,
                value=value,
                actual_weight=actual,
                contribution=value * actual if value is not None and actual is not None else None,
                evidence_level="可计算" if value is not None else "缺失",
                missing_reason=None if value is not None else missing[name],
            )
        )
    return ScoreExplanation(
        score_version="1.3",
        total_weight=sum(weights.values()),
        evaluated_weight=available,
        information_level=information_level,
        dimensions=dimensions,
    )
