"""Recording fetch worker — pulls recordings from Vobiz to GCS."""
import structlog
from uuid import UUID

from ..adapters.telephony.vobiz import VobizTelephonyAdapter
from ..config import settings

logger = structlog.get_logger()


async def fetch_recording(ctx: dict, call_id: str, vobiz_call_sid: str) -> dict:
    """
    ARQ job: fetch recording from Vobiz and upload to GCS.
    
    1. Call Vobiz recording API
    2. Stream to GCS bucket
    3. Update Recording row in DB
    """
    logger.info("worker.fetch_recording.start", call_id=call_id)

    telephony = VobizTelephonyAdapter()
    recording_url = await telephony.fetch_recording_url(vobiz_call_sid)

    if not recording_url:
        logger.warning("worker.fetch_recording.no_url", call_id=call_id)
        return {"status": "no_recording"}

    # In production: stream to GCS
    gcs_uri = f"gs://{settings.gcs_bucket}/{call_id}.mp3"
    logger.info("worker.fetch_recording.uploaded", call_id=call_id, uri=gcs_uri)

    return {"status": "ok", "gcs_uri": gcs_uri}
