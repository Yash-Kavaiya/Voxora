"""Calls API — create, list, detail."""
from pathlib import Path
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..adapters.runtime.bolna import BolnaAgentRuntimeAdapter
from ..adapters.runtime.retell import RetellAgentRuntimeAdapter
from ..adapters.runtime.vapi import VapiAgentRuntimeAdapter
from ..adapters.telephony.vobiz import VobizTelephonyAdapter
from ..config import settings
from ..domain.models import (
    CallCreate,
    CallDetailRecording,
    CallDetailResponse,
    CallDetailTurn,
    CallResponse,
    TurnResponse,
)
from ..persistence.repositories import CallRepo, TurnRepo
from ..persistence.session import get_db

router = APIRouter(prefix="/api/calls", tags=["calls"])

PROMPTS_DIR = Path(__file__).parent.parent.parent.parent / "prompts"

RUNTIME_ADAPTERS = {
    "vapi": VapiAgentRuntimeAdapter,
    "retell": RetellAgentRuntimeAdapter,
    "bolna": BolnaAgentRuntimeAdapter,
}


def get_prompt() -> str:
    """Load the hardcoded Phase 0 prompt."""
    prompt_file = PROMPTS_DIR / "phase0-spike.md"
    if prompt_file.exists():
        return prompt_file.read_text()
    return "You are a friendly outbound sales agent for Voxora AI. Qualify the lead."


@router.post("", response_model=CallResponse, status_code=201)
async def create_call(body: CallCreate, db: AsyncSession = Depends(get_db)):
    """Initiate a new outbound call."""
    repo = CallRepo(db)
    call = await repo.create(
        to_number=body.to_number,
        from_number=settings.vobiz_from_number,
        runtime_provider=body.runtime_provider,
        hardcoded_prompt_version=body.hardcoded_prompt_version,
    )

    runtime_cls = RUNTIME_ADAPTERS.get(body.runtime_provider)
    if not runtime_cls:
        raise HTTPException(status_code=400, detail=f"Unknown runtime: {body.runtime_provider}")

    runtime = runtime_cls()
    prompt = get_prompt()

    try:
        connect_target = await runtime.prepare_call(
            call_id=call.id,
            hardcoded_prompt=prompt,
            metadata={"runtime": body.runtime_provider},
        )

        telephony = VobizTelephonyAdapter()
        answer_url = f"{settings.vobiz_webhook_base_url}/webhooks/vobiz/answer"
        status_url = f"{settings.vobiz_webhook_base_url}/webhooks/vobiz/status"

        call_sid = await telephony.start_outbound_call(
            to_number=body.to_number,
            from_number=settings.vobiz_from_number,
            answer_url=answer_url,
            status_callback_url=status_url,
            custom_params={"call_id": str(call.id), "runtime": body.runtime_provider},
        )

        call.vobiz_call_sid = call_sid
        call.runtime_call_id = str(connect_target)
        await db.flush()

    except Exception as e:
        call.status = "failed"
        await db.flush()
        raise HTTPException(status_code=502, detail=f"Failed to initiate call: {str(e)}")

    return call


@router.get("", response_model=list[CallResponse])
async def list_calls(
    runtime: Optional[str] = None,
    status_filter: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List calls with optional filters."""
    effective_status = status_filter or status
    repo = CallRepo(db)
    calls = await repo.list_calls(
        runtime=runtime,
        status=effective_status,
        limit=limit,
        offset=offset,
    )
    return calls


@router.get("/{call_id}", response_model=CallDetailResponse)
async def get_call(call_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get call detail with turns and recording."""
    repo = CallRepo(db)
    call = await repo.get(call_id)
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")

    turns = [
        CallDetailTurn(
            speaker=t.speaker,
            text=t.text,
            started_at_ms=t.started_at_ms,
        )
        for t in call.turns
    ]
    recording = None
    if call.recording:
        recording = CallDetailRecording(
            id=call.recording.id,
            duration_seconds=call.recording.duration_seconds,
        )

    return CallDetailResponse(
        call=CallResponse.model_validate(call, from_attributes=True),
        turns=turns,
        recording=recording,
    )


@router.get("/{call_id}/turns", response_model=list[TurnResponse])
async def get_call_turns(call_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get all transcript turns for a call."""
    repo = TurnRepo(db)
    turns = await repo.get_by_call(call_id)
    return turns
