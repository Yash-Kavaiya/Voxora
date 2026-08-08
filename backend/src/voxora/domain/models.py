"""Pure domain models (not ORM — used for business logic and API contracts)."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from .call_state_machine import CallStatus


class CallCreate(BaseModel):
    """Request to initiate a new outbound call."""
    to_number: str = Field(..., pattern=r"^\+[1-9]\d{6,14}$", description="E.164 format")
    runtime_provider: str = Field(default="vapi", description="vapi | retell | bolna")
    hardcoded_prompt_version: str = Field(default="phase0-v1")


class CallResponse(BaseModel):
    """Call record returned by list/create endpoints."""
    id: UUID
    to_number: str
    from_number: str
    runtime_provider: str
    status: CallStatus
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    cost_estimate_cents: Optional[int] = None
    vobiz_call_sid: Optional[str] = None
    runtime_call_id: Optional[str] = None
    hardcoded_prompt_version: Optional[str] = "phase0-v1"
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CallDetailTurn(BaseModel):
    """Turn shape embedded in call detail responses."""
    speaker: str
    text: str
    started_at_ms: int


class CallDetailRecording(BaseModel):
    """Recording summary embedded in call detail responses."""
    id: UUID
    duration_seconds: Optional[int] = None


class CallDetailResponse(BaseModel):
    """Full call detail with transcript and recording."""
    call: CallResponse
    turns: list[CallDetailTurn]
    recording: Optional[CallDetailRecording] = None


class TurnResponse(BaseModel):
    """A single turn in the conversation transcript."""
    id: UUID
    call_id: UUID
    speaker: str
    text: str
    started_at_ms: int
    confidence: Optional[float] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RecordingResponse(BaseModel):
    """Recording metadata."""
    id: UUID
    call_id: UUID
    storage_uri_primary: str
    storage_uri_mirror: Optional[str] = None
    duration_seconds: Optional[int] = None
    mime_type: str = "audio/mpeg"
    size_bytes: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SpikeRunCreate(BaseModel):
    """Record a manual spike-run scoring."""
    runtime_provider: str
    call_id: UUID
    test_number_category: str = Field(..., description="india_landline | india_mobile | international")
    ttft_ms: int
    interruption_rubric_score: int = Field(ge=1, le=5)
    transcript_accuracy_score: int = Field(ge=1, le=5)
    voice_quality_mos: int = Field(ge=1, le=5)
    cost_cents: int
    notes: str = ""


class SpikeRunResponse(BaseModel):
    """Spike run record."""
    id: UUID
    runtime_provider: str
    call_id: UUID
    test_number_category: str
    ttft_ms: int
    interruption_rubric_score: int
    transcript_accuracy_score: int
    voice_quality_mos: int
    cost_cents: int
    notes: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SpikeSummary(BaseModel):
    """Aggregated spike comparison across runtimes (frontend contract)."""
    runtime_provider: str
    n: int
    avg_ttft: Optional[float] = None
    avg_mos: Optional[float] = None
    avg_cost: Optional[float] = None


class SpikeDecisionResponse(BaseModel):
    """ADR decision for the spike dashboard banner."""
    chosen: Optional[str] = None
    link: str = "https://github.com/voxora/voxora/blob/main/docs/adr/0001-phase0-runtime-choice.md"
