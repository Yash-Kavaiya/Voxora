"""Vapi agent runtime adapter."""
import hashlib
import hmac
from uuid import UUID

import httpx
import structlog

from ...config import settings
from ...domain.events import CallEndEvent, RuntimeConnectTarget, SIPConnect, TurnEvent

logger = structlog.get_logger()


class VapiAgentRuntimeAdapter:
    """Vapi managed runtime — connects via SIP."""

    def __init__(self):
        self.api_key = settings.vapi_api_key
        self.api_base = settings.vapi_api_base
        self.client = httpx.AsyncClient(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=30.0,
        )

    async def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict
    ) -> RuntimeConnectTarget:
        """Create a Vapi phone call agent and return SIP target."""
        response = await self.client.post("/call/phone", json={
            "assistant": {
                "firstMessage": "Hello! This is Voxora AI. How are you today?",
                "model": {
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "system", "content": hardcoded_prompt}],
                },
                "voice": {"provider": "11labs", "voiceId": "pNInz6obpgDQGcFmaJgB"},
            },
            "metadata": {"voxora_call_id": str(call_id), **metadata},
        })
        response.raise_for_status()
        data = response.json()
        logger.info("vapi.call_prepared", vapi_call_id=data.get("id"))

        return SIPConnect(
            sip_uri=data.get("phoneCallSipUri", f"sip:{data['id']}@sip.vapi.ai"),
            headers={"X-Vapi-Call-Id": data["id"]},
        )

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify Vapi webhook using shared secret."""
        signature = headers.get("x-vapi-signature", "")
        if not signature or not self.api_key:
            return False
        expected = hmac.new(self.api_key.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)

    def parse_transcript_event(self, payload: dict) -> TurnEvent:
        """Parse Vapi transcript webhook."""
        message = payload.get("message", payload)
        return TurnEvent(
            call_id=UUID(message["metadata"]["voxora_call_id"]),
            speaker="agent" if message.get("role") == "assistant" else "user",
            text=message.get("transcript", message.get("content", "")),
            started_at_ms=int(message.get("timestamp", 0) * 1000),
            confidence=message.get("confidence"),
        )

    def parse_end_event(self, payload: dict) -> CallEndEvent:
        """Parse Vapi end-of-call event."""
        message = payload.get("message", payload)
        return CallEndEvent(
            provider_call_sid=message.get("call", {}).get("id", ""),
            duration_seconds=int(message.get("duration", 0)),
            recording_url=message.get("recordingUrl"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        """Estimate cost: ~$0.05/min for Vapi."""
        minutes = duration_seconds / 60
        return int(minutes * 5)  # 5 cents per minute
