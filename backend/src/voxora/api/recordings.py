"""Recordings API — signed URL access."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import RecordingResponse
from ..persistence.orm import RecordingORM
from ..persistence.repositories import RecordingRepo
from ..persistence.session import get_db

router = APIRouter(prefix="/api/recordings", tags=["recordings"])


@router.get("/by-call/{call_id}", response_model=RecordingResponse)
async def get_recording_by_call(call_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get recording metadata for a call."""
    repo = RecordingRepo(db)
    recording = await repo.get_by_call(call_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found")
    return recording


@router.get("/{recording_id}")
async def stream_recording(recording_id: UUID, db: AsyncSession = Depends(get_db)):
    """Redirect to the recording URL for browser playback."""
    result = await db.execute(
        select(RecordingORM).where(RecordingORM.id == recording_id)
    )
    recording = result.scalar_one_or_none()
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found")
    return RedirectResponse(url=recording.storage_uri_primary)


@router.get("/by-call/{call_id}/download")
async def download_recording_by_call(call_id: UUID, db: AsyncSession = Depends(get_db)):
    """Redirect to a signed URL for recording download."""
    repo = RecordingRepo(db)
    recording = await repo.get_by_call(call_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found")
    return RedirectResponse(url=recording.storage_uri_primary)
