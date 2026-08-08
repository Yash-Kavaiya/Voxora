"""Webhook and adapter event types."""
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# --- RuntimeConnectTarget (discriminated union) ---

class SIPConnect(BaseModel):
    """Runtime expects a SIP bridge (e.g., Vapi)."""
    kind: Literal["sip"] = "sip"
    sip_uri: str
    headers: dict[str, str] = Field(default_factory=dict)


class WebSocketStream(BaseModel):
    """Runtime expects a WebSocket stream (e.g., Retell)."""
    kind: Literal["ws_stream"] = "ws_stream"
    stream_url: str
    params: dict[str, str] = Field(default_factory=dict)


class BolnaInboundBridge(BaseModel):
    """Bolna-specific connect mode."""
    kind: Literal["bolna_bridge"] = "bolna_bridge"
    agent_id: str
    callback_url: str


RuntimeConnectTarget = SIPConnect | WebSocketStream | BolnaInboundBridge


# --- Webhook events ---

class AnswerWebhookEvent(BaseModel):
    """Parsed from Vobiz answer webhook."""
    provider_call_sid: str
    to_number: str
    from_number: str


class StatusWebhookEvent(BaseModel):
    """Parsed from Vobiz status callback."""
    provider_call_sid: str
    provider_status: str
    duration_seconds: Optional[int] = None
    recording_url: Optional[str] = None


class TurnEvent(BaseModel):
    """A single transcript turn from the runtime."""
    call_id: UUID
    speaker: Literal["agent", "user"] = Field(..., description="Must be agent or user")
    text: str
    started_at_ms: int
    confidence: Optional[float] = None


class CallEndEvent(BaseModel):
    """Runtime signals call ended."""
    provider_call_sid: str
    duration_seconds: Optional[int] = None
    recording_url: Optional[str] = None
