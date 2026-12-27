"""Build and inject API services without duplicating business logic."""

import logging
from dataclasses import dataclass
from threading import Lock
from time import perf_counter

from fastapi import Request

from app.agents.skill_explainer import SkillExplainer
from app.business.batch_analyzer import BatchAnalyzer
from app.core.config import Settings, load_settings
from app.core.logging import log_event
from app.graph.workflow import build_dependencies, build_workflow
from app.rag.personal import LocalReranker
from app.services.embedding import BGEEmbeddingClient
from app.services.llm import LLMClient

logger = logging.getLogger("jobpilot")
_services_lock = Lock()


@dataclass(frozen=True)
class ApiServices:
    settings: Settings
    resume_parser: object
    jd_analyzer: object
    matching_engine: object
    batch_analyzer: BatchAnalyzer
    workflow: object
    skill_explainer: SkillExplainer | None = None
    reranker: LocalReranker | None = None
    llm: LLMClient | None = None


def build_default_services(settings: Settings | None = None) -> ApiServices:
    started = perf_counter()
    settings = settings or load_settings()
    try:
        llm = LLMClient(settings)
        embedding = BGEEmbeddingClient(
            settings.embedding_model_path,
            device=settings.embedding_device,
        )
    except Exception as exc:
        log_event(
            logger,
            "services.initialization.failed",
            level=logging.ERROR,
            node="api.services",
            status="failed",
            duration_ms=round((perf_counter() - started) * 1000, 2),
            error_type=type(exc).__name__,
        )
        raise
    # One dependency graph for both the standalone endpoints and the workflow,
    # so a component can never be wired into one path but missing from the other.
    dependencies = build_dependencies(settings, llm=llm, embedding=embedding)
    result = ApiServices(
        settings=settings,
        resume_parser=dependencies.resume_parser,
        jd_analyzer=dependencies.jd_analyzer,
        matching_engine=dependencies.matching_engine,
        batch_analyzer=dependencies.batch_analyzer,
        workflow=build_workflow(dependencies),
        skill_explainer=SkillExplainer(llm),
        reranker=LocalReranker(settings),
        llm=llm,
    )
    log_event(
        logger,
        "services.initialization.completed",
        node="api.services",
        status="success",
        duration_ms=round((perf_counter() - started) * 1000, 2),
    )
    return result


def get_services(request: Request) -> ApiServices:
    services = getattr(request.app.state, "services", None)
    if services is None:
        with _services_lock:
            services = getattr(request.app.state, "services", None)
            if services is None:
                services = request.app.state.services_factory()
                request.app.state.services = services
    return services
