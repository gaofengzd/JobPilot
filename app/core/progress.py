"""Optional per-request workflow events. Do not include source text."""

from contextvars import ContextVar

progress_sink = ContextVar("progress_sink", default=None)


def progress(stage: str, **fields):
    sink = progress_sink.get()
    if sink:
        sink({"type": "progress", "stage": stage, **fields})
