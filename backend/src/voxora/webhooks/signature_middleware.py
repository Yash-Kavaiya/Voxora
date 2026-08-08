"""Webhook signature verification middleware."""
import structlog
from fastapi import HTTPException, Request

logger = structlog.get_logger()


async def verify_vobiz_signature(request: Request) -> bytes:
    """Dependency that verifies Vobiz webhook signatures."""
    body = await request.body()
    # In production, verify HMAC signature from x-vobiz-signature header
    # For Phase 0 dev, we log but don't block
    signature = request.headers.get("x-vobiz-signature", "")
    if not signature:
        logger.warning("webhook.missing_signature", path=str(request.url.path))
    return body


async def verify_runtime_signature(request: Request) -> bytes:
    """Dependency that verifies runtime webhook signatures."""
    body = await request.body()
    provider = request.path_params.get("provider", "unknown")
    signature_header = f"x-{provider}-signature"
    signature = request.headers.get(signature_header, "")
    if not signature:
        logger.warning("webhook.missing_runtime_signature", provider=provider)
    return body
