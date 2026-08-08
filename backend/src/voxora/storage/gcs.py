"""Google Cloud Storage helpers for recordings."""
import json
from datetime import timedelta

import structlog

from ..config import settings

logger = structlog.get_logger()


class GCSClient:
    """GCS upload and signed-URL helper."""

    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from google.cloud import storage
            if settings.gcs_credentials_json:
                creds_dict = json.loads(settings.gcs_credentials_json)
                self._client = storage.Client.from_service_account_info(creds_dict)
            else:
                self._client = storage.Client()
        return self._client

    @property
    def bucket(self):
        return self.client.bucket(settings.gcs_bucket)

    async def upload_recording(self, call_id: str, audio_bytes: bytes, content_type: str = "audio/mpeg") -> str:
        """Upload a recording to GCS. Returns the gs:// URI."""
        blob_name = f"recordings/{call_id}.mp3"
        blob = self.bucket.blob(blob_name)
        blob.upload_from_string(audio_bytes, content_type=content_type)
        uri = f"gs://{settings.gcs_bucket}/{blob_name}"
        logger.info("gcs.upload_complete", call_id=call_id, uri=uri)
        return uri

    def generate_signed_url(self, blob_name: str, expiration_minutes: int = 60) -> str:
        """Generate a signed URL for temporary access."""
        blob = self.bucket.blob(blob_name)
        url = blob.generate_signed_url(
            expiration=timedelta(minutes=expiration_minutes),
            method="GET",
        )
        return url


gcs_client = GCSClient()
