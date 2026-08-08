"""Bolna agent runtime adapter."""
import hashlib
import hmac
from uuid import UUID

import httpx
import structlog

from ...config import settings
from ...domain.events import BolnaInboundBridge, CallEndEvent, RuntimeConnectTarget, TurnEvent

logger = structlog.get_logger()


class BolnaAgentRuntimeAdapter:
    """Bolna managed runtime — India-focused, connects via bridge."""

    def __init__(self):
        self.api_key = settings.bolna_api_key
        self.api_base = settings.bolna_api_base
        self.client = httpx.AsyncClient(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=30.0,
        )

    async def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict
    ) -> RuntimeConnectTarget:
        """Set up Bolna agent and return bridge target."""
        response = await self.client.post("/agents", json={
            "agent_name": f"voxora-{call_id}",
            "agent_type": "lead_qualification",
            "tasks": [{
                "task_type": "conversation",
                "toolchain": {"execution": "parallel"},
                "tools_config": {
                    "llm_agent": {
                        "model": "gpt-4o-mini",
                        "agent_flow_type": "streaming",
                        "system_prompt": hardcoded_prompt,
                    },
                    "synthesizer": {"provider": "elevenlabs", "voice": "default"},
                    "transcriber": {"provider": "deepgram", "model": "nova-2"},
                },
            }],
            "metadata": {"voxora_call_id": str(call_id)},
        })
        response.raise_for_status()
        data = response.json()
        agent_id = data["agent_id"]
        logger.info("bolna.call_prepared", bolna_agent_id=agent_id)

        return BolnaInboundBridge(
            agent_id=agent_id,
            callback_url=f"{self.api_base}/call/stream/{agent_id}",
        )

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify Bolna webhook signature."""
        signature = headers.get("x-bolna-signature", "")
        if not signature or not self.api_key:
            return False
        expected = hmac.new(self.api_key.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)

    def parse_transcript_event(self, payload: dict) -> TurnEvent:
        """Parse Bolna transcript event."""
        return TurnEvent(
            call_id=UUID(payload["metadata"]["voxora_call_id"]),
            speaker="agent" if payload.get("type") == "llm" else "user",
            text=payload.get("text", ""),
            started_at_ms=int(payload.get("timestamp_ms", 0)),
            confidence=payload.get("confidence"),
        )

    def parse_end_event(self, payload: dict) -> CallEndEvent:
        """Parse Bolna call-end event."""
        return CallEndEvent(
            provider_call_sid=payload.get("agent_id", ""),
            duration_seconds=payload.get("duration_seconds"),
            recording_url=payload.get("recording_url"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        """Estimate cost: ~$0.04/min for Bolna (India-optimized)."""
        minutes = duration_seconds / 60
        return int(minutes * 4)
