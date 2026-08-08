"""Runtime webhook handlers (per-provider transcript + end events)."""
import json
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..adapters.runtime.bolna import BolnaAgentRuntimeAdapter
from ..adapters.runtime.retell import RetellAgentRuntimeAdapter
from ..adapters.runtime.vapi import VapiAgentRuntimeAdapter
from ..api.sse import publish_turn
from ..domain.call_state_machine import CallStatus, transition
from ..persistence.repositories import CallRepo, TurnRepo
from ..persistence.session import get_db

logger = structlog.get_logger()
router = APIRouter(prefix="/webhooks/runtime", tags=["webhooks"])

RUNTIME_ADAPTERS = {
    "vapi": VapiAgentRuntimeAdapter,
    "retell": RetellAgentRuntimeAdapter,
    "bolna": BolnaAgentRuntimeAdapter,
}


@router.post("/{provider}/transcript")
async def runtime_transcript(provider: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Receive transcript events from the agent runtime."""
    body = await request.body()
    payload = json.loads(body)
    logger.info("webhook.runtime.transcript", provider=provider)

    adapter_cls = RUNTIME_ADAPTERS.get(provider)
    if not adapter_cls:
        return {"status": "unknown_provider"}

    adapter = adapter_cls()
    turn_event = adapter.parse_transcript_event(payload)

    # Persist the turn
    repo = TurnRepo(db)
    turn = await repo.create(
        call_id=turn_event.call_id,
        speaker=turn_event.speaker,
        text=turn_event.text,
        started_at_ms=turn_event.started_at_ms,
        confidence=turn_event.confidence,
    )

    # Publish to SSE subscribers
    publish_turn(turn_event.call_id, {
        "id": str(turn.id),
        "speaker": turn.speaker,
        "text": turn.text,
        "started_at_ms": turn.started_at_ms,
    })

    return {"status": "ok"}


@router.post("/{provider}/end")
async def runtime_end(provider: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Receive call-end events from the agent runtime."""
    body = await request.body()
    payload = json.loads(body)
    logger.info("webhook.runtime.end", provider=provider)

    adapter_cls = RUNTIME_ADAPTERS.get(provider)
    if not adapter_cls:
        return {"status": "unknown_provider"}

    adapter = adapter_cls()
    end_event = adapter.parse_end_event(payload)

    # Find and update the call
    repo = CallRepo(db)
    call = await repo.get_by_vobiz_sid(end_event.provider_call_sid)
    if call:
        try:
            new_status = transition(CallStatus(call.status), "completed")
            kwargs = {"duration_seconds": end_event.duration_seconds}
            cost = adapter.estimate_cost(end_event.duration_seconds or 0, {})
            kwargs["cost_estimate_cents"] = cost
            await repo.update_status(call.id, new_status, **kwargs)
        except Exception as e:
            logger.warning("webhook.runtime.end.transition_error", error=str(e))

    return {"status": "ok"}
