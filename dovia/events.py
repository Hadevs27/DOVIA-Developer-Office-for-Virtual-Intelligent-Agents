"""Realtime event hub + persistent event logging (PRD §21.2)."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from .models import Event as EventModel


class EventBus:
    """In-process pub/sub for WebSocket clients + event persistence."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    async def publish(self, envelope: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            try:
                q.put_nowait(envelope)
            except asyncio.QueueFull:
                pass

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)


bus = EventBus()


def envelope(
    event_type: str,
    payload: dict[str, Any] | None = None,
    *,
    workflow_id: str | None = None,
    task_id: str | None = None,
    agent_role: str | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    return {
        "event_id": f"EVT-{uuid.uuid4().hex[:12]}",
        "type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "correlation_id": correlation_id or f"COR-{uuid.uuid4().hex[:8]}",
        "payload": {
            **(payload or {}),
            **({"workflow_id": workflow_id} if workflow_id else {}),
            **({"task_id": task_id} if task_id else {}),
            **({"agent_role": agent_role} if agent_role else {}),
        },
    }


def persist_event(
    db: Session,
    event_type: str,
    payload: dict[str, Any] | None = None,
    *,
    workflow_id: str | None = None,
    task_id: str | None = None,
    agent_role: str | None = None,
    correlation_id: str | None = None,
) -> EventModel:
    ev = envelope(
        event_type,
        payload,
        workflow_id=workflow_id,
        task_id=task_id,
        agent_role=agent_role,
        correlation_id=correlation_id,
    )
    row = EventModel(
        event_id=ev["event_id"],
        workflow_id=workflow_id,
        task_id=task_id,
        agent_role=agent_role,
        event_type=event_type,
        payload=ev["payload"],
        correlation_id=ev["correlation_id"],
    )
    db.add(row)
    db.commit()
    return row


async def emit(
    db: Session,
    event_type: str,
    payload: dict[str, Any] | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """Persist then publish (state saved before event is broadcast)."""
    persist_event(db, event_type, payload, **kw)
    ev = envelope(
        event_type,
        payload,
        workflow_id=kw.get("workflow_id"),
        task_id=kw.get("task_id"),
        agent_role=kw.get("agent_role"),
        correlation_id=kw.get("correlation_id"),
    )
    await bus.publish(ev)
    return ev


def emit_sync(
    db: Session,
    event_type: str,
    payload: dict[str, Any] | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """Synchronous variant for background worker code: persist then schedule publish."""
    persist_event(db, event_type, payload, **kw)
    ev = envelope(
        event_type,
        payload,
        workflow_id=kw.get("workflow_id"),
        task_id=kw.get("task_id"),
        agent_role=kw.get("agent_role"),
        correlation_id=kw.get("correlation_id"),
    )
    loop = bus._loop
    if loop is not None and loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(bus.publish(ev), loop)
        except Exception:
            pass
    return ev
