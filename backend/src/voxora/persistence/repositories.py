"""Data access repositories."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..domain.call_state_machine import CallStatus
from .orm import ADRDecisionORM, CallORM, RecordingORM, SpikeRunORM, TurnORM


class CallRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        to_number: str,
        from_number: str,
        runtime_provider: str,
        hardcoded_prompt_version: str = "phase0-v1",
    ) -> CallORM:
        call = CallORM(
            to_number=to_number,
            from_number=from_number,
            runtime_provider=runtime_provider,
            status=CallStatus.INITIATED,
            hardcoded_prompt_version=hardcoded_prompt_version,
        )
        self.session.add(call)
        await self.session.flush()
        return call

    async def get(self, call_id: UUID) -> Optional[CallORM]:
        result = await self.session.execute(
            select(CallORM)
            .options(selectinload(CallORM.turns), selectinload(CallORM.recording))
            .where(CallORM.id == call_id)
        )
        return result.scalar_one_or_none()

    async def get_by_vobiz_sid(self, sid: str) -> Optional[CallORM]:
        result = await self.session.execute(
            select(CallORM).where(CallORM.vobiz_call_sid == sid)
        )
        return result.scalar_one_or_none()

    async def list_calls(
        self,
        runtime: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CallORM]:
        query = select(CallORM).order_by(CallORM.created_at.desc())
        if runtime:
            query = query.where(CallORM.runtime_provider == runtime)
        if status:
            query = query.where(CallORM.status == status)
        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update_status(self, call_id: UUID, status: CallStatus, **kwargs) -> None:
        call = await self.get(call_id)
        if call:
            call.status = status.value
            for key, value in kwargs.items():
                setattr(call, key, value)
            await self.session.flush()


class TurnRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, call_id: UUID, speaker: str, text: str, started_at_ms: int, confidence: Optional[float] = None) -> TurnORM:
        turn = TurnORM(
            call_id=call_id,
            speaker=speaker,
            text=text,
            started_at_ms=started_at_ms,
            confidence=confidence,
        )
        self.session.add(turn)
        await self.session.flush()
        return turn

    async def get_by_call(self, call_id: UUID) -> list[TurnORM]:
        result = await self.session.execute(
            select(TurnORM).where(TurnORM.call_id == call_id).order_by(TurnORM.started_at_ms)
        )
        return list(result.scalars().all())


class RecordingRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, call_id: UUID, storage_uri_primary: str, **kwargs) -> RecordingORM:
        recording = RecordingORM(call_id=call_id, storage_uri_primary=storage_uri_primary, **kwargs)
        self.session.add(recording)
        await self.session.flush()
        return recording

    async def get_by_call(self, call_id: UUID) -> Optional[RecordingORM]:
        result = await self.session.execute(
            select(RecordingORM).where(RecordingORM.call_id == call_id)
        )
        return result.scalar_one_or_none()


class SpikeRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **kwargs) -> SpikeRunORM:
        run = SpikeRunORM(**kwargs)
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_summary(self) -> list[dict]:
        """Get aggregated metrics per runtime provider."""
        query = (
            select(
                SpikeRunORM.runtime_provider,
                func.count().label("total_calls"),
                func.avg(SpikeRunORM.ttft_ms).label("avg_ttft_ms"),
                func.avg(SpikeRunORM.interruption_rubric_score).label("avg_interruption_score"),
                func.avg(SpikeRunORM.transcript_accuracy_score).label("avg_transcript_accuracy"),
                func.avg(SpikeRunORM.voice_quality_mos).label("avg_voice_quality"),
                func.avg(SpikeRunORM.cost_cents).label("avg_cost_cents"),
            )
            .group_by(SpikeRunORM.runtime_provider)
        )
        result = await self.session.execute(query)
        rows = result.all()
        summaries = []
        for row in rows:
            # Weighted score: lower TTFT is better, higher scores are better, lower cost is better
            weighted = (
                (1000 - min(row.avg_ttft_ms, 1000)) / 1000 * 0.25
                + row.avg_interruption_score / 5 * 0.25
                + row.avg_transcript_accuracy / 5 * 0.25
                + row.avg_voice_quality / 5 * 0.15
                + (500 - min(row.avg_cost_cents, 500)) / 500 * 0.10
            )
            summaries.append({
                "runtime_provider": row.runtime_provider,
                "total_calls": row.total_calls,
                "avg_ttft_ms": float(row.avg_ttft_ms),
                "avg_interruption_score": float(row.avg_interruption_score),
                "avg_transcript_accuracy": float(row.avg_transcript_accuracy),
                "avg_voice_quality": float(row.avg_voice_quality),
                "avg_cost_cents": float(row.avg_cost_cents),
                "weighted_score": round(weighted, 4),
            })
        return sorted(summaries, key=lambda x: x["weighted_score"], reverse=True)
