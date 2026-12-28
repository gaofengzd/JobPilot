"""POST with optional SSE. The default remains a normal JSON response."""

import asyncio
import json
import logging

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from app.core.logging import log_event
from app.core.progress import progress_sink


def respond(request, action, status_code=200):
    if "text/event-stream" not in request.headers.get("accept", ""):
        return action()

    async def events():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()

        def execute():
            token = progress_sink.set(
                lambda event: loop.call_soon_threadsafe(queue.put_nowait, event)
            )
            try:
                return {"type": "result", "data": action().model_dump(mode="json")}
            except Exception as exc:
                log_event(
                    logging.getLogger("jobpilot"),
                    "stream.failed",
                    status="failed",
                    error_type=type(exc).__name__,
                )
                detail = (
                    exc.detail if isinstance(exc, HTTPException) else "分析失败，请查看后端日志。"
                )
                return {"type": "error", "detail": detail, "request_id": request.state.request_id}
            finally:
                progress_sink.reset(token)
                log_event(logging.getLogger("jobpilot"), "operation.finished", status="finished")

        async def produce():
            await queue.put(await asyncio.to_thread(execute))

        task = asyncio.create_task(produce())
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=10)
                except TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                if event["type"] != "progress":
                    break
        finally:
            if not task.done():
                log_event(
                    logging.getLogger("jobpilot"), "stream.disconnected", status="disconnected"
                )
            task.cancel()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        status_code=status_code,
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
