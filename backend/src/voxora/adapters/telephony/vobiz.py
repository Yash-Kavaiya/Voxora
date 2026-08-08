"""Vobiz telephony adapter — India's Twilio-like platform."""
import hashlib
import hmac
from typing import Any

import httpx
import structlog

from ...config import settings
from ...domain.events import (
    AnswerWebhookEvent,
    BolnaInboundBridge,
    RuntimeConnectTarget,
    SIPConnect,
    StatusWebhookEvent,
    WebSocketStream,
)

logger = structlog.get_logger()


class VobizTelephonyAdapter:
    """Vobiz implementation of the TelephonyAdapter Protocol."""

    def __init__(self):
        self.account_sid = settings.vobiz_account_sid
        self.auth_token = settings.vobiz_auth_token
        self.api_base = settings.vobiz_api_base
        self.client = httpx.AsyncClient(
            base_url=self.api_base,
            auth=(self.account_sid, self.auth_token),
            timeout=30.0,
        )

    async def start_outbound_call(
        self,
        to_number: str,
        from_number: str,
        answer_url: str,
        status_callback_url: str,
        custom_params: dict[str, Any] | None = None,
    ) -> str:
        """Initiate an outbound call via Vobiz REST API."""
        payload = {
            "To": to_number,
            "From": from_number,
            "Url": answer_url,
            "StatusCallback": status_callback_url,
            "StatusCallbackMethod": "POST",
            "Record": True,
        }
        if custom_params:
            payload.update(custom_params)

        logger.info("vobiz.start_outbound_call", to=to_number, from_=from_number)

        response = await self.client.post(
            f"/Accounts/{self.account_sid}/Calls.json",
            data=payload,
        )
        response.raise_for_status()
        data = response.json()
        call_sid = data["sid"]
        logger.info("vobiz.call_initiated", call_sid=call_sid)
        return call_sid

    async def hangup_call(self, provider_call_sid: str) -> None:
        """Force-hangup an active call."""
        response = await self.client.post(
            f"/Accounts/{self.account_sid}/Calls/{provider_call_sid}.json",
            data={"Status": "completed"},
        )
        response.raise_for_status()
        logger.info("vobiz.call_hangup", call_sid=provider_call_sid)

    async def fetch_recording_url(self, provider_call_sid: str) -> str | None:
        """Get the recording URL for a completed call."""
        response = await self.client.get(
            f"/Accounts/{self.account_sid}/Calls/{provider_call_sid}/Recordings.json"
        )
        response.raise_for_status()
        data = response.json()
        recordings = data.get("recordings", [])
        if recordings:
            return f"{self.api_base}{recordings[0]['uri'].replace('.json', '.mp3')}"
        return None

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        """Verify Vobiz webhook signature using HMAC-SHA256."""
        signature = headers.get("x-vobiz-signature", "")
        if not signature:
            return False
        expected = hmac.new(
            self.auth_token.encode(),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(signature, expected)

    def parse_answer_webhook(self, payload: dict) -> AnswerWebhookEvent:
        """Parse Vobiz answer webhook payload."""
        return AnswerWebhookEvent(
            provider_call_sid=payload["CallSid"],
            to_number=payload["To"],
            from_number=payload["From"],
        )

    def parse_status_webhook(self, payload: dict) -> StatusWebhookEvent:
        """Parse Vobiz status callback payload."""
        return StatusWebhookEvent(
            provider_call_sid=payload["CallSid"],
            provider_status=payload["CallStatus"],
            duration_seconds=int(payload.get("CallDuration", 0)) or None,
            recording_url=payload.get("RecordingUrl"),
        )

    def render_bridge_to_runtime_xml(self, target: RuntimeConnectTarget) -> str:
        """Generate VobizXML that bridges the answered call to the agent runtime."""
        if isinstance(target, SIPConnect):
            headers_xml = "".join(
                f'<Parameter name="{k}" value="{v}"/>\n' for k, v in target.headers.items()
            )
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Dial>
        <Sip>{target.sip_uri}
            {headers_xml}
        </Sip>
    </Dial>
</Response>"""

        elif isinstance(target, WebSocketStream):
            params_xml = "".join(
                f'<Parameter name="{k}" value="{v}"/>\n' for k, v in target.params.items()
            )
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Connect>
        <Stream url="{target.stream_url}">
            {params_xml}
        </Stream>
    </Connect>
</Response>"""

        elif isinstance(target, BolnaInboundBridge):
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Connect>
        <Stream url="{target.callback_url}">
            <Parameter name="agent_id" value="{target.agent_id}"/>
        </Stream>
    </Connect>
</Response>"""

        raise ValueError(f"Unknown RuntimeConnectTarget kind: {type(target)}")
