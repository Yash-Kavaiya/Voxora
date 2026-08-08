"""ARQ worker settings."""
from arq.connections import RedisSettings

from ..config import settings
from .recording_fetch import fetch_recording


class WorkerSettings:
    """ARQ worker configuration."""
    functions = [fetch_recording]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 10
    job_timeout = 300  # 5 minutes max per job
