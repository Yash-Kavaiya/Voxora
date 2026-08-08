"""AgentRuntimeAdapter Protocol — the contract all managed runtimes implement."""
from typing import Protocol
from uuid import UUID

from ...domain.events import CallEndEvent, RuntimeConnectTarget, TurnEvent


class AgentRuntimeAdapter(Protocol):
    """Abstract agent runtime interface."""

    async def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict
    ) -> RuntimeConnectTarget:
        """Set up the runtime for an incoming call. Returns connection target."""
        ...

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify the authenticity of a runtime webhook."""
        ...

    def parse_transcript_event(self, payload: dict) -> TurnEvent:
        """Parse a transcript turn event from the runtime."""
        ...

    def parse_end_event(self, payload: dict) -> CallEndEvent:
        """Parse a call-end event from the runtime."""
        ...

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        """Estimate cost in cents for the call."""
        ...
