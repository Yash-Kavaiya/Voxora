"""TelephonyAdapter Protocol — the contract all telephony providers implement."""
from typing import Protocol

from ...domain.events import AnswerWebhookEvent, RuntimeConnectTarget, StatusWebhookEvent


class TelephonyAdapter(Protocol):
    """Abstract telephony provider interface."""

    async def start_outbound_call(
        self,
        to_number: str,
        from_number: str,
        answer_url: str,
        status_callback_url: str,
        custom_params: dict,
    ) -> str:
        """Initiate an outbound call. Returns provider_call_sid."""
        ...

    async def hangup_call(self, provider_call_sid: str) -> None:
        """Force-hangup an active call."""
        ...

    async def fetch_recording_url(self, provider_call_sid: str) -> str | None:
        """Get the recording URL for a completed call."""
        ...

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify the authenticity of an incoming webhook."""
        ...

    def parse_answer_webhook(self, payload: dict) -> AnswerWebhookEvent:
        """Parse the answer webhook payload."""
        ...

    def parse_status_webhook(self, payload: dict) -> StatusWebhookEvent:
        """Parse the status callback payload."""
        ...

    def render_bridge_to_runtime_xml(self, runtime_connect_target: RuntimeConnectTarget) -> str:
        """Generate XML response that bridges the call to the agent runtime."""
        ...
