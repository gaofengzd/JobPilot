from dataclasses import dataclass

from app.schemas.tracking import ApplicationEvent

STAGE_RANK = {"ready": 0, "applied": 1, "interview": 2, "closed": 3}
KIND_STAGE = {
    "prepared": "ready",
    "submitted": "applied",
    "replied": "applied",
    "written_test": "applied",
    "interview": "interview",
    "offer": "closed",
    "rejected": "closed",
    "withdrawn": "closed",
    "closed": "closed",
    "legacy_snapshot": None,
}
CLOSING_KINDS = {"offer", "rejected", "withdrawn", "closed"}


@dataclass(frozen=True)
class EventProjection:
    stage: str
    applied_at: str | None
    closed_at: str | None
    outcome: str | None
    events: list[ApplicationEvent]


def effective_events(events: list[ApplicationEvent]) -> list[ApplicationEvent]:
    by_id = {str(event.id): event for event in events}
    superseded: dict[str, str] = {}
    for event in events:
        if event.kind != "corrected" or event.supersedes_id is None:
            continue
        target = str(event.supersedes_id)
        if target not in by_id:
            raise ValueError("更正目标不属于当前投递轮次")
        if target in superseded:
            raise ValueError("同一事件不能被重复更正")
        superseded[target] = str(event.id)
    for target in superseded:
        seen = {target}
        current = target
        while current in superseded:
            current = superseded[current]
            if current in seen:
                raise ValueError("更正关系不能形成循环")
            seen.add(current)
    active = [event for event in events if str(event.id) not in superseded]
    return sorted(active, key=lambda event: (event.occurred_at, event.recorded_at, str(event.id)))


def project_events(events: list[ApplicationEvent]) -> EventProjection:
    active = effective_events(events)
    stage = "ready"
    submitted: list[str] = []
    closing: list[ApplicationEvent] = []
    for event in active:
        submitted.extend([event.occurred_at] if event.kind == "submitted" else [])
        closing.extend([event] if event.kind in CLOSING_KINDS else [])
        if event.kind == "legacy_snapshot":
            candidate = event.effective_stage
            if candidate and STAGE_RANK[candidate] > STAGE_RANK[stage]:
                stage = candidate
        else:
            candidate = KIND_STAGE.get(event.kind)
            if candidate and STAGE_RANK[candidate] > STAGE_RANK[stage]:
                stage = candidate
    last_closing = closing[-1] if closing else None
    return EventProjection(
        stage=stage,
        applied_at=min(submitted) if submitted else None,
        closed_at=last_closing.occurred_at if last_closing else None,
        outcome=last_closing.kind if last_closing else None,
        events=active,
    )
