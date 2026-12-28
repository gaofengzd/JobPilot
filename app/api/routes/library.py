"""Local library routes; existing stateless analysis stays available."""

import hashlib
import json
import logging
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from app.agents.learning_planner import EMPTY_RETRIEVAL_WARNING
from app.api.dependencies import ApiServices, get_services
from app.api.routes.agent import execute_workflow
from app.api.stream import respond
from app.business.workbench import prepare_application, prepare_interview
from app.core.logging import log_event
from app.graph.state import create_detail_state
from app.rag.personal import search_materials
from app.schemas.application_kit import OperationStatus
from app.schemas.gap import SkillExplanationInput, SkillExplanationResult
from app.schemas.library import (
    ImportRequest,
    InstantReport,
    InstantRunInput,
    JobCardLabel,
    JobDraft,
    JobMark,
    LibraryJob,
    PreviewRun,
    PreviewRunInput,
    ResumeDraft,
    RunSummary,
    SavedResume,
    SavedRun,
    SavedRunInput,
)
from app.schemas.material import MaterialDraft, MaterialQuery, MaterialResult, MaterialSummary
from app.schemas.report import FinalReport
from app.schemas.workbench import (
    ApplicationRecord,
    ApplicationUpdate,
    InterviewCard,
    Preferences,
    Preparation,
)
from app.services.analysis import compare_jobs as analyze_postings
from app.services.job_import import (
    MAX_IMAGE_BYTES,
    MAX_IMAGES,
    ImportProblem,
    PublicJobImporter,
    ScreenshotOCR,
)
from app.services.library import ExistingJob, InvalidSourceUrl, LibraryStore
from app.services.operations import OperationConflict, reserve_operation
from app.services.tracking import TrackingConflict, TrackingError, TrackingStore
from app.utils.resume_files import MAX_RESUME_BYTES, ResumeDocument, load_resume_bytes

router = APIRouter(prefix="/library", tags=["library"])
logger = logging.getLogger("jobpilot")
ocr = ScreenshotOCR()
_detail_locks: dict[tuple[UUID, int], Lock] = {}
_detail_locks_guard = Lock()


def _detail_lock(identity: UUID, index: int) -> Lock:
    key = (identity, index)
    with _detail_locks_guard:
        lock = _detail_locks.get(key)
        if lock is None:
            lock = Lock()
            _detail_locks[key] = lock
        return lock


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


Store = Annotated[LibraryStore, Depends(get_library)]
Services = Annotated[ApiServices, Depends(get_services)]


def missing():
    return HTTPException(404, "记录不存在或已删除")


@router.get("/materials", response_model=list[MaterialSummary])
def list_materials(store: Store):
    return [MaterialSummary(id=m["id"], name=m["name"]) for m in store.materials()]


@router.post("/materials", response_model=MaterialSummary, status_code=201)
def save_material(payload: MaterialDraft, store: Store):
    row = store.add_material(payload)
    return MaterialSummary(id=row["id"], name=row["name"])


@router.delete("/materials/{identity}", status_code=204)
def delete_material(identity: UUID, store: Store):
    if not store.delete_material(identity):
        raise missing()
    return Response(status_code=204)


@router.post("/materials/search", response_model=MaterialResult)
def search_personal(payload: MaterialQuery, store: Store, services: Services):
    return search_materials(
        store.materials(), payload, services.matching_engine.embedding, services.reranker
    )


@router.get("/jobs", response_model=list[LibraryJob])
def list_jobs(store: Store):
    return store.jobs()


@router.post("/jobs", response_model=LibraryJob, status_code=201)
def add_job(draft: JobDraft, store: Store, replace_existing: bool = False):
    try:
        result = store.add_job(draft, replace_existing)
    except ExistingJob as exc:
        log_event(logger, "import.revision_conflict", node="library.import", status="conflict")
        raise HTTPException(
            409, {"message": "该岗位已有旧版，确认后可保存新版。", "job_id": str(exc)}
        ) from None
    except InvalidSourceUrl:
        raise HTTPException(422, "来源链接格式无效") from None
    log_event(logger, "library.job.saved", node="library", status="success")
    return result


@router.get("/jobs/{identity}/revisions", response_model=list[LibraryJob])
def job_revisions(identity: UUID, store: Store):
    return store.revisions(identity)


@router.post("/import/link", response_model=JobDraft)
def import_link(payload: ImportRequest, request: Request):
    importer = getattr(request.app.state, "public_importer", None) or PublicJobImporter()
    try:
        draft = importer.draft(payload.url)
    except ImportProblem as exc:
        log_event(logger, "library.link.rejected", node="library.import", status="failed")
        raise HTTPException(422, str(exc)) from None
    log_event(logger, "library.link.preview", node="library.import", status="success")
    return draft


@router.post("/import/search")
def search_board(payload: ImportRequest, request: Request):
    if not payload.query.strip():
        raise HTTPException(422, "请填写岗位关键词或编号")
    importer = getattr(request.app.state, "public_importer", None) or PublicJobImporter()
    try:
        return importer.search(payload.url, payload.query)
    except ImportProblem as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/import/screenshots")
async def import_screenshots(images: list[UploadFile] = File(...)):
    if not 1 <= len(images) <= MAX_IMAGES:
        raise HTTPException(422, "每个岗位请上传 1 至 5 张截图")
    blobs = []
    for image in images:
        image_bytes = await image.read(MAX_IMAGE_BYTES + 1)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "单张截图不得超过 5 MB")
        blobs.append(image_bytes)
    try:
        result = await run_in_threadpool(ocr.recognize, blobs)
    except ImportProblem as exc:
        raise HTTPException(422, str(exc)) from None
    log_event(logger, "library.ocr.preview", node="library.import", status="success")
    return {"text": result}


@router.patch("/jobs/{identity}", response_model=LibraryJob)
def update_job(identity: UUID, mark: JobMark, store: Store):
    result = store.update_job(identity, mark)
    if result is None:
        raise missing()
    return result


@router.patch("/jobs/{identity}/label", response_model=LibraryJob)
def update_card_label(identity: UUID, card: JobCardLabel, store: Store, request: Request):
    result = store.set_card_label(identity, card)
    if result is None:
        raise missing()
    log_event(
        logger, "library.job.label_updated", request_id=request.state.request_id, status="success"
    )
    return result


@router.delete("/jobs/{identity}", status_code=204)
def delete_job(identity: UUID, store: Store):
    if not store.delete_job(identity):
        raise missing()
    return Response(status_code=204)


@router.get("/resumes", response_model=list[SavedResume])
def list_resumes(store: Store):
    return store.resumes()


@router.get("/resumes/active", response_model=SavedResume | None)
def active_resume(store: Store):
    return store.active_resume()


@router.put("/resumes/active/{identity}", response_model=SavedResume)
def activate_resume(identity: UUID, store: Store, request: Request):
    result = store.activate_resume(identity)
    if result is None:
        raise missing()
    log_event(
        logger, "library.resume.activated", request_id=request.state.request_id, status="success"
    )
    return result


@router.post("/resumes", response_model=SavedResume, status_code=201)
def add_resume(draft: ResumeDraft, store: Store, request: Request, activate: bool = False):
    document = load_resume_bytes("saved-resume.txt", draft.text.encode("utf-8"))
    result = store.add_resume(draft.name, document, activate)
    log_event(logger, "library.resume.saved", request_id=request.state.request_id, status="success")
    return result


@router.post("/resumes/file", response_model=SavedResume, status_code=201)
async def add_resume_file(
    store: Store, request: Request, file: UploadFile = File(...), activate: bool = False
):
    data = await file.read(MAX_RESUME_BYTES + 1)
    document = await run_in_threadpool(load_resume_bytes, file.filename or "", data)
    result = await run_in_threadpool(
        store.add_resume, document.source_id.removeprefix("resume:"), document, activate, data
    )
    log_event(logger, "library.resume.saved", request_id=request.state.request_id, status="success")
    return result


@router.get("/resumes/{identity}/preview", response_class=Response)
def preview_resume(identity: UUID, store: Store, request: Request) -> Response:
    preview = store.resume_preview(identity)
    if preview is None:
        raise missing()
    content, media_type = preview
    log_event(
        logger, "library.resume.previewed", request_id=request.state.request_id, status="success"
    )
    return Response(
        content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": "attachment",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/resumes/{identity}", status_code=204)
def delete_resume(identity: UUID, store: Store):
    if not store.delete_resume(identity):
        raise missing()
    return Response(status_code=204)


@router.get("/runs", response_model=list[RunSummary])
def list_runs(store: Store):
    return store.runs()


@router.post("/runs/preview", response_model=PreviewRun)
def preview_run(payload: PreviewRunInput, request: Request, store: Store, services: Services):
    resume = store.resume(payload.resume_id)
    if resume is None:
        raise missing()
    result = compare_jobs(
        [payload.job], resume[1], payload.preferences, request, services, need_advice=False
    )
    log_event(
        logger,
        "library.run.preview",
        request_id=request.state.request_id,
        status=result.report.status,
    )
    return result


@router.post("/skills/explain", response_model=SkillExplanationResult)
def explain_skills(
    payload: SkillExplanationInput, request: Request, services: Services
) -> SkillExplanationResult:
    if services.skill_explainer is None:
        raise HTTPException(503, "技能解释服务暂不可用")
    return services.skill_explainer.explain(payload.items, request_id=request.state.request_id)


def _operation_digest(payload) -> str:
    return hashlib.sha256(
        json.dumps(
            payload.model_dump(mode="json", exclude={"operation_id"}),
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()


@router.post("/runs/instant", response_model=InstantReport | OperationStatus)
def instant_run(payload: InstantRunInput, request: Request, store: Store, services: Services):
    if len(payload.jobs) > services.settings.max_jobs:
        raise HTTPException(422, "超过配置的单次岗位数量上限")
    resume = store.resume(payload.resume_id)
    if resume is None:
        raise missing()
    try:
        existing = reserve_operation(
            store, "instant", payload.operation_id, _operation_digest(payload)
        )
    except OperationConflict as exc:
        raise HTTPException(409, str(exc)) from None
    if existing is not None:
        return existing

    def analyze():
        result = compare_jobs(
            payload.jobs,
            resume[1],
            payload.preferences,
            request,
            services,
            need_advice=payload.need_advice,
            quick_compare=False,
        )
        log_event(
            logger,
            "library.run.instant",
            request_id=request.state.request_id,
            status=result.report.status,
        )
        token = uuid4()
        request.app.state.instant_reports.put(token, (monotonic(), payload.jobs, result.report))
        if payload.operation_id:
            with store.connection() as db:
                db.execute(
                    "UPDATE generation_operations SET resource_id = ?, state = 'completed' "
                    "WHERE operation_type = 'instant' AND operation_id = ?",
                    (str(token), payload.operation_id),
                )
        return InstantReport(
            **result.report.model_dump(), conditions=result.conditions, detail_token=token
        )

    return respond(request, analyze, 200)


@router.post("/runs/instant/{token}/detail/{index}", response_model=FinalReport)
def instant_detail(token: UUID, index: int, request: Request, services: Services):
    snapshot = request.app.state.instant_reports.get(token)
    if not snapshot or monotonic() - snapshot[0] > 900:
        raise HTTPException(410, "本次分析快照已失效，请重新分析。")
    _, jobs, report = snapshot
    if not any(item.job_index == index for item in report.match_results):
        raise missing()
    state = create_detail_state(
        [j.text for j in jobs], [j.source for j in jobs], report, index, request.state.request_id
    )
    state["learning_enabled"] = False
    log_event(logger, "library.instant.reuse", node="library", status="running", job_index=index)
    return execute_workflow(state, services)


@router.get("/runs/{identity}", response_model=SavedRun)
def get_run(identity: UUID, store: Store):
    result = store.run(identity)
    if result is None:
        raise missing()
    return result


@router.delete("/runs/{identity}", status_code=204)
def delete_run(identity: UUID, store: Store):
    if not store.delete_run(identity):
        raise missing()
    return Response(status_code=204)


@router.post("/runs", response_model=SavedRun | OperationStatus, status_code=201)
def create_run(payload: SavedRunInput, request: Request, store: Store, services: Services):
    if len(payload.job_ids) > services.settings.max_jobs:
        raise HTTPException(422, "超过配置的单次岗位数量上限")
    resume = store.resume(payload.resume_id)
    selected = store.selected_jobs(payload.job_ids)
    if resume is None or any(job is None for job in selected):
        raise missing()
    name, document = resume
    jobs = [job for job in selected if job is not None]
    try:
        existing = reserve_operation(store, "run", payload.operation_id, _operation_digest(payload))
    except OperationConflict as exc:
        raise HTTPException(409, str(exc)) from None
    if existing is not None:
        if existing.resource_id:
            return store.run(existing.resource_id)
        return existing

    def analyze():
        comparison = compare_jobs(
            jobs,
            document,
            payload.preferences,
            request,
            services,
            need_advice=payload.need_advice,
            quick_compare=payload.quick_compare,
        )
        result = store.add_run(
            payload.resume_id,
            name,
            jobs,
            comparison.report,
            comparison.conditions,
            operation_id=payload.operation_id,
        )
        log_event(logger, "library.run.saved", node="library", status=result.report.status)
        return result

    return respond(request, analyze, 201)


def compare_jobs(
    jobs,
    document: ResumeDocument,
    preferences: Preferences,
    request: Request,
    services: ApiServices,
    **options,
) -> PreviewRun:
    return analyze_postings(
        jobs,
        document,
        preferences,
        request.state.request_id,
        lambda state: execute_workflow(state, services),
        **options,
    )


@router.post("/runs/{identity}/retry/{index}", response_model=SavedRun, status_code=201)
def retry_job(identity: UUID, index: int, request: Request, store: Store, services: Services):
    run = store.run(identity)
    if run is None or not 0 <= index < len(run.jobs):
        raise missing()
    if index not in run.report.job_errors and index not in run.report.match_errors:
        raise HTTPException(409, "此岗位已有可用结果，无需重试。")
    resume = store.resume(run.resume_id)
    if resume is None:
        raise HTTPException(409, "原简历版本已删除。请使用当前简历重新对比。")
    job = run.jobs[index]
    result = compare_jobs([job], resume[1], Preferences(), request, services, need_advice=False)

    def rebase(evidence):
        return evidence.model_copy(update={"source_id": "job:0"}) if evidence else None

    conditions = [
        check.model_copy(
            update={
                "evidence": rebase(check.evidence),
                "additional_evidence": [rebase(item) for item in check.additional_evidence],
            }
        )
        for check in run.conditions.get(index, [])
        if check.key != "education"
    ]
    conditions.extend(check for check in result.conditions[0] if check.key == "education")
    saved = store.add_run(run.resume_id, run.resume_name, [job], result.report, {0: conditions})
    log_event(
        logger,
        "library.run.job_retried",
        request_id=request.state.request_id,
        node="library",
        status=saved.status,
        job_index=index,
    )
    return saved


def checked_run(store: LibraryStore, identity: UUID, index: int):
    run = store.run(identity)
    if (
        run is None
        or not any(m.job_index == index for m in run.report.match_results)
        or not any(j.job_index == index for j in run.report.job_profiles)
    ):
        raise missing()
    return run


@router.post("/runs/{identity}/detail/{index}", response_model=FinalReport)
def generate_detail(
    identity: UUID,
    index: int,
    request: Request,
    store: Store,
    services: Services,
    retry_empty: bool = False,
):
    with _detail_lock(identity, index):
        run = checked_run(store, identity, index)
        cached = run.detail_reports.get(index)
        if cached and not cached.errors and (cached.resume_suggestions or not retry_empty):
            if cached.learning_plan is None and not cached.retrieved_context:
                return cached
            learning_warnings = (
                set(cached.learning_plan.warnings) if cached.learning_plan else set()
            )
            return cached.model_copy(
                update={
                    "learning_plan": None,
                    "retrieved_context": [],
                    "warnings": [
                        warning
                        for warning in cached.warnings
                        if warning not in learning_warnings
                        and EMPTY_RETRIEVAL_WARNING not in warning
                    ],
                }
            )
        state = create_detail_state(
            [job.text for job in run.jobs],
            [job.source for job in run.jobs],
            run.report,
            index,
            request.state.request_id,
        )
        state["learning_enabled"] = False
        log_event(logger, "library.detail.reuse", node="library", status="running", job_index=index)
        result = execute_workflow(state, services)
        store.save_detail(identity, index, result, base=run.report)
        return result


@router.get("/runs/{identity}/prepare/{index}", response_model=Preparation)
def preparation(identity: UUID, index: int, store: Store):
    run = checked_run(store, identity, index)
    result = prepare_application(run.report, index, run.conditions.get(index, []))
    log_event(
        logger, "library.preparation.completed", node="library", status="success", job_index=index
    )
    return result


@router.get("/applications", response_model=list[ApplicationRecord])
def applications(store: Store):
    return store.applications()


@router.put("/applications/{identity}", response_model=ApplicationRecord)
def update_application(identity: UUID, payload: ApplicationUpdate, store: Store):
    try:
        result = TrackingStore(store).update_legacy(identity, payload)
    except TrackingConflict as exc:
        raise HTTPException(
            409, {"message": "请通过投递事件或更正更新阶段。", "revision": exc.current}
        ) from None
    except TrackingError as exc:
        raise HTTPException(404, str(exc)) from None
    log_event(logger, "library.application.updated", node="library", status="success")
    return result


@router.get("/runs/{identity}/interview/{index}", response_model=InterviewCard)
def interview_card(identity: UUID, index: int, store: Store):
    run = checked_run(store, identity, index)
    result = prepare_interview(run.report, index)
    log_event(
        logger, "library.interview.completed", node="library", status="success", job_index=index
    )
    return result
