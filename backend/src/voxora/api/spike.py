"""Spike comparison API."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import SpikeDecisionResponse, SpikeRunCreate, SpikeRunResponse, SpikeSummary
from ..persistence.orm import ADRDecisionORM
from ..persistence.repositories import SpikeRepo
from ..persistence.session import get_db

router = APIRouter(prefix="/api/spike", tags=["spike"])

ADR_LINK = "https://github.com/voxora/voxora/blob/main/docs/adr/0001-phase0-runtime-choice.md"


@router.post("/runs", response_model=SpikeRunResponse, status_code=201)
async def create_spike_run(body: SpikeRunCreate, db: AsyncSession = Depends(get_db)):
    """Record a spike-run scoring."""
    repo = SpikeRepo(db)
    run = await repo.create(
        runtime_provider=body.runtime_provider,
        call_id=body.call_id,
        test_number_category=body.test_number_category,
        ttft_ms=body.ttft_ms,
        interruption_rubric_score=body.interruption_rubric_score,
        transcript_accuracy_score=body.transcript_accuracy_score,
        voice_quality_mos=body.voice_quality_mos,
        cost_cents=body.cost_cents,
        notes=body.notes,
    )
    return run


@router.get("/summary", response_model=list[SpikeSummary])
async def get_spike_summary(db: AsyncSession = Depends(get_db)):
    """Get aggregated spike comparison across runtimes."""
    repo = SpikeRepo(db)
    rows = await repo.get_summary()
    return [
        SpikeSummary(
            runtime_provider=row["runtime_provider"],
            n=row["total_calls"],
            avg_ttft=row["avg_ttft_ms"],
            avg_mos=row["avg_voice_quality"],
            avg_cost=row["avg_cost_cents"],
        )
        for row in rows
    ]


@router.get("/decision", response_model=SpikeDecisionResponse)
async def get_spike_decision(db: AsyncSession = Depends(get_db)):
    """Return the committed runtime spike ADR decision, if present."""
    result = await db.execute(
        select(ADRDecisionORM)
        .where(ADRDecisionORM.decision_key == "phase0-runtime-choice")
        .order_by(ADRDecisionORM.decided_at.desc())
        .limit(1)
    )
    adr = result.scalar_one_or_none()
    return SpikeDecisionResponse(
        chosen=adr.chosen_value if adr else None,
        link=ADR_LINK,
    )
