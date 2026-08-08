"""Server-Sent Events for live transcript streaming."""
import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from ..persistence.repositories import TurnRepo
from ..persistence.session import get_db

router = APIRouter(prefix="/api/calls", tags=["calls"])

# In-memory pub/sub for SSE (production would use Redis pub/sub)
_subscribers: dict[UUID, list[asyncio.Queue]] = {}


def publish_turn(call_id: UUID, turn_data: dict) -> None:
    """Publish a new turn to all subscribers of a call."""
    if call_id in _subscribers:
        for queue in _subscribers[call_id]:
            queue.put_nowait(turn_data)


@router.get("/{call_id}/transcript/stream")
async def stream_transcript(call_id: UUID, db: AsyncSession = Depends(get_db)):
    """SSE endpoint for live transcript streaming."""

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()
        _subscribers.setdefault(call_id, []).append(queue)
        try:
            # First, send existing turns
            repo = TurnRepo(db)
            existing_turns = await repo.get_by_call(call_id)
            for turn in existing_turns:
                yield {
                    "event": "turn",
                    "data": json.dumps({
                        "id": str(turn.id),
                        "speaker": turn.speaker,
                        "text": turn.text,
                        "started_at_ms": turn.started_at_ms,
                    }),
                }

            # Then stream new turns as they arrive
            while True:
                try:
                    turn_data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield {"event": "turn", "data": json.dumps(turn_data)}
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": ""}
        finally:
            _subscribers[call_id].remove(queue)
            if not _subscribers[call_id]:
                del _subscribers[call_id]

    return EventSourceResponse(event_generator())
