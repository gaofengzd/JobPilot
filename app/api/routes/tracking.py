"""Application tracking routes: attempts, events, reminders, feedback, stats (R12)."""

import logging
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from starlette.concurrency import run_in_threadpool

from app.business.application_stats import compute_stats
from app.business.feedback import preview_feedback
from app.core.logging import log_event
from app.schemas.tracking import (
    ApplicationEvent,
    ApplicationStats,
    Attempt,
    AttemptCreate,
    DeletionImpact,
    EventCreate,
    FeedbackPreview,
    Reminder,
    ReminderCreate,
    ReminderPatch,
    Timeline,
)
from app.services.job_import import MAX_IMAGE_BYTES, ImportProblem, ScreenshotOCR
from app.services.library import LibraryStore
from app.services.tracking import (
    TrackingConflict,
    TrackingError,
    TrackingIdempotencyConflict,
    TrackingStore,
    parse_dt,
)

router = APIRouter(prefix="/library", tags=["tracking"])
logger = logging.getLogger("jobpilot")
ocr = ScreenshotOCR()


def get_library(request: Request) -> LibraryStore:
    return request.app.state.library


def get_tracking(request: Request) -> TrackingStore:
    return TrackingStore(request.app.state.library)


Store = Annotated[LibraryStore, Depends(get_library)]
Tracking = Annotated[TrackingStore, Depends(get_tracking)]


def _missing():
    return HTTPException(404, "记录不存在或已删除")


@router.post("/applications/{job_id}/attempts", response_model=Attempt, status_code=201)
def create_attempt(job_id: UUID, payload: AttemptCreate, store: Tracking):
    try:
        return store.create_attempt(job_id, payload)
    except TrackingIdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except TrackingError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/attempts/{attempt_id}/events", response_model=ApplicationEvent, status_code=201)
def add_event(attempt_id: UUID, payload: EventCreate, store: Tracking):
    try:
        return store.add_event(attempt_id, payload)
    except TrackingIdempotencyConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except TrackingConflict as exc:
        raise HTTPException(
            409, {"message": "该投递轮次已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    except TrackingError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/applications/{job_id}/timeline", response_model=Timeline)
def timeline(job_id: UUID, store: Tracking):
    return store.timeline(job_id)


@router.get("/jobs/{job_id}/deletion-impact", response_model=DeletionImpact)
def deletion_impact(job_id: UUID, store: Tracking):
    try:
        return store.deletion_impact(job_id)
    except TrackingError as exc:
        raise HTTPException(404, str(exc)) from None


@router.get("/reminders", response_model=list[Reminder])
def list_reminders(store: Tracking, from_: str = Query(alias="from"), to: str = Query(...)):
    try:
        if parse_dt(from_) >= parse_dt(to):
            raise ValueError("提醒查询区间必须为正区间")
        return store.list_reminders(from_, to)
    except (TrackingError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/attempts/{attempt_id}/reminders", response_model=Reminder, status_code=201)
def add_reminder(attempt_id: UUID, payload: ReminderCreate, store: Tracking):
    try:
        return store.add_reminder(attempt_id, payload)
    except TrackingError as exc:
        raise HTTPException(422, str(exc)) from None


@router.patch("/reminders/{reminder_id}", response_model=Reminder)
def patch_reminder(reminder_id: UUID, payload: ReminderPatch, store: Tracking):
    try:
        result = store.patch_reminder(reminder_id, payload)
    except TrackingConflict as exc:
        raise HTTPException(
            409, {"message": "该提醒已被更新，请刷新后重试。", "revision": exc.current}
        ) from None
    if result is None:
        raise _missing()
    return result


@router.get("/reminders/{reminder_id}/calendar.ics", response_class=Response)
def reminder_ics(reminder_id: UUID, store: Tracking):
    reminder = store.reminder(reminder_id)
    if reminder is None:
        raise _missing()
    return Response(
        content=_ics(reminder),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="reminder-{reminder_id}.ics"'},
    )


@router.post("/feedback/preview", response_model=FeedbackPreview)
async def feedback_preview(
    store: Store, text: Annotated[str | None, Form()] = None, image: UploadFile = File(None)
):
    content = (text or "").strip()
    if image is not None:
        data = await image.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "截图不得超过 5 MB")
        try:
            content = await run_in_threadpool(ocr.recognize, [data])
        except ImportProblem as exc:
            raise HTTPException(422, str(exc)) from None
    if not content:
        raise HTTPException(422, "请粘贴消息文本或上传截图")
    result = preview_feedback(content, store.jobs())
    log_event(logger, "feedback.previewed", node="tracking", status="success")
    return result


@router.get("/application-stats", response_model=ApplicationStats)
def application_stats(
    store: Tracking,
    library: Store,
    from_: str = Query(alias="from"),
    to: str = Query(...),
    group_by: str = "channel",
):
    try:
        from_dt = parse_dt(from_)
        to_dt = parse_dt(to)
        if from_dt >= to_dt:
            raise ValueError("统计查询区间必须为正区间")
        if group_by not in {"channel", "variant", "role"}:
            raise ValueError("不支持的统计分组")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    result = compute_stats(
        store.all_attempts(),
        store.all_events(),
        library.jobs(),
        from_=from_dt,
        to=to_dt,
        group_by=group_by,
    )
    log_event(logger, "stats.computed", node="tracking", status="success")
    return result


def _ics(reminder: Reminder) -> str:
    uid = f"jobpilot-reminder-{reminder.id}@jobpilot.local"
    start = _fold("DTSTART:" + _dt(reminder.due_at))
    stamp = _fold("DTSTAMP:" + _dt(datetime.now().astimezone().isoformat(timespec="seconds")))
    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//JobPilot//Reminders//CN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"{stamp}\r\n"
        f"{start}\r\n"
        "SUMMARY:JobPilot 跟进提醒\r\n"
        "STATUS:CONFIRMED\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


def _dt(value: str) -> str:
    parsed = parse_dt(value)
    return parsed.astimezone().strftime("%Y%m%dT%H%M%S")


def _fold(line: str) -> str:
    if len(line) <= 75:
        return line
    return line[:75] + "\r\n " + line[75:]
