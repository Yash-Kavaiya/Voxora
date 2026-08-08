"""Vobiz webhook handlers."""
import json

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..adapters.runtime.bolna import BolnaAgentRuntimeAdapter
from ..adapters.runtime.retell import RetellAgentRuntimeAdapter
from ..adapters.runtime.vapi import VapiAgentRuntimeAdapter
from ..adapters.telephony.vobiz import VobizTelephonyAdapter
from ..domain.call_state_machine import CallStatus, transition
from ..persistence.repositories import CallRepo
from ..persistence.session import get_db
from .signature_middleware import verify_vobiz_signature

logger = structlog.get_logger()
router = APIRouter(prefix="/webhooks/vobiz", tags=["webhooks"])

RUNTIME_ADAPTERS = {
    "vapi": VapiAgentRuntimeAdapter,
    "retell": RetellAgentRuntimeAdapter,
    "bolna": BolnaAgentRuntimeAdapter,
}


@router.post("/answer")
async def answer_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Vobiz Answer URL — called when the outbound call is answered.
    Returns VobizXML that bridges the call to the chosen runtime.
    """
    form_data = await request.form()
    payload = dict(form_data)
    logger.info("webhook.vobiz.answer", call_sid=payload.get("CallSid"))

    telephony = VobizTelephonyAdapter()
    event = telephony.parse_answer_webhook(payload)

    # Find the call
    repo = CallRepo(db)
    call = await repo.get_by_vobiz_sid(event.provider_call_sid)
    if not call:
        logger.error("webhook.vobiz.answer.call_not_found", sid=event.provider_call_sid)
        return Response(content="<Response><Hangup/></Response>", media_type="application/xml")

    # Transition to in_progress
    new_status = transition(CallStatus(call.status), "answered")
    await repo.update_status(call.id, new_status)

    # Get the runtime connect target
    runtime_cls = RUNTIME_ADAPTERS.get(call.runtime_provider)
    if not runtime_cls:
        return Response(content="<Response><Hangup/></Response>", media_type="application/xml")

    runtime = runtime_cls()
    from ..api.calls import get_prompt
    prompt = get_prompt()

    connect_target = await runtime.prepare_call(
        call_id=call.id,
        hardcoded_prompt=prompt,
        metadata={"runtime": call.runtime_provider},
    )

    xml_response = telephony.render_bridge_to_runtime_xml(connect_target)
    return Response(content=xml_response, media_type="application/xml")


@router.post("/status")
async def status_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Vobiz status callback — called on call state changes.
    """
    form_data = await request.form()
    payload = dict(form_data)
    logger.info("webhook.vobiz.status", call_sid=payload.get("CallSid"), status=payload.get("CallStatus"))

    telephony = VobizTelephonyAdapter()
    event = telephony.parse_status_webhook(payload)

    repo = CallRepo(db)
    call = await repo.get_by_vobiz_sid(event.provider_call_sid)
    if not call:
        logger.error("webhook.vobiz.status.call_not_found", sid=event.provider_call_sid)
        return {"status": "ignored"}

    # Map Vobiz status to our events
    status_map = {
        "ringing": "ringing",
        "in-progress": "answered",
        "completed": "completed",
        "failed": "failed",
        "busy": "failed",
        "no-answer": "no_answer",
        "canceled": "canceled",
    }

    our_event = status_map.get(event.provider_status, "failed")
    try:
        new_status = transition(CallStatus(call.status), our_event)
        kwargs = {}
        if event.duration_seconds:
            kwargs["duration_seconds"] = event.duration_seconds
        if new_status == CallStatus.COMPLETED:
            from datetime import datetime, timezone
            kwargs["ended_at"] = datetime.now(timezone.utc)
        await repo.update_status(call.id, new_status, **kwargs)

        # If completed, enqueue recording fetch
        if new_status == CallStatus.COMPLETED and event.recording_url:
            logger.info("webhook.vobiz.enqueue_recording_fetch", call_id=str(call.id))
            # In production: arq enqueue here

    except Exception as e:
        logger.warning("webhook.vobiz.status.transition_error", error=str(e))

    return {"status": "ok"}
