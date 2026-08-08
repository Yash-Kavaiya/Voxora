"""Retell agent runtime adapter."""
import hashlib
import hmac
from uuid import UUID

import httpx
import structlog

from ...config import settings
from ...domain.events import CallEndEvent, RuntimeConnectTarget, TurnEvent, WebSocketStream

logger = structlog.get_logger()


class RetellAgentRuntimeAdapter:
    """Retell managed runtime — connects via WebSocket stream."""

    def __init__(self):
        self.api_key = settings.retell_api_key
        self.api_base = settings.retell_api_base
        self.client = httpx.AsyncClient(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=30.0,
        )

    async def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict
    ) -> RuntimeConnectTarget:
        """Register a Retell call and return WebSocket stream target."""
        response = await self.client.post("/v2/create-phone-call", json={
            "agent_id": metadata.get("retell_agent_id", "default"),
            "metadata": {"voxora_call_id": str(call_id)},
            "retell_llm_dynamic_variables": {"system_prompt": hardcoded_prompt},
        })
        response.raise_for_status()
        data = response.json()
        logger.info("retell.call_prepared", retell_call_id=data.get("call_id"))

        return WebSocketStream(
            stream_url=data.get("ws_url", f"wss://api.retellai.com/audio-websocket/{data['call_id']}"),
            params={"format": "mulaw", "sample_rate": "8000"},
        )

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify Retell webhook signature."""
        signature = headers.get("x-retell-signature", "")
        if not signature or not self.api_key:
            return False
        expected = hmac.new(self.api_key.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)

    def parse_transcript_event(self, payload: dict) -> TurnEvent:
        """Parse Retell transcript event."""
        return TurnEvent(
            call_id=UUID(payload["metadata"]["voxora_call_id"]),
            speaker="agent" if payload.get("role") == "agent" else "user",
            text=payload.get("content", ""),
            started_at_ms=int(payload.get("timestamp_ms", 0)),
            confidence=payload.get("confidence"),
        )

    def parse_end_event(self, payload: dict) -> CallEndEvent:
        """Parse Retell end-of-call event."""
        return CallEndEvent(
            provider_call_sid=payload.get("call_id", ""),
            duration_seconds=payload.get("call_duration_seconds"),
            recording_url=payload.get("recording_url"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        """Estimate cost: ~$0.07/min for Retell."""
        minutes = duration_seconds / 60
        return int(minutes * 7)
