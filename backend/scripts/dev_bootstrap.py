"""Bootstrap a local SQLite database for development without Docker."""
import argparse
import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from voxora.config import settings
from voxora.domain.call_state_machine import CallStatus
from voxora.persistence.base import Base
from voxora.persistence.orm import CallORM, SpikeRunORM, TurnORM  # noqa: F401


def _sqlite_path(url: str) -> Path | None:
    if not url.startswith("sqlite"):
        return None
    # sqlite+aiosqlite:///./voxora_dev.db or sqlite+aiosqlite:///C:/path/db.db
    raw = url.split("///", 1)[-1]
    return Path(raw)


async def main(reset: bool = False) -> None:
    url = settings.database_url
    if not url.startswith("sqlite"):
        raise SystemExit(
            f"dev_bootstrap only supports SQLite (got {url}). "
            "Set DATABASE_URL=sqlite+aiosqlite:///./voxora_dev.db"
        )

    db_path = _sqlite_path(url)

    if db_path and db_path.exists() and not reset:
        print(f"SQLite database already exists at {db_path} — skipping bootstrap")
        print(f"DATABASE_URL={url}")
        return

    if db_path and db_path.exists() and reset:
        try:
            db_path.unlink()
        except PermissionError:
            raise SystemExit(
                f"Cannot reset {db_path} — database is in use. "
                "Stop the backend server and run bootstrap again."
            ) from None

    if db_path and db_path.parent != Path("."):
        db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_async_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        call = CallORM(
            id=uuid4(),
            to_number="+919876543210",
            from_number="+911234567890",
            runtime_provider="vapi",
            status=CallStatus.COMPLETED.value,
            started_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            duration_seconds=142,
            cost_estimate_cents=45,
            vobiz_call_sid="CA_demo_001",
            hardcoded_prompt_version="phase0-v1",
        )
        session.add(call)
        session.add(
            TurnORM(
                call_id=call.id,
                speaker="agent",
                text="Hi, this is Voxora calling about your interest in voice AI.",
                started_at_ms=1200,
            )
        )
        session.add(
            TurnORM(
                call_id=call.id,
                speaker="user",
                text="Sure, tell me more.",
                started_at_ms=5400,
            )
        )
        session.add(
            SpikeRunORM(
                runtime_provider="vapi",
                call_id=call.id,
                test_number_category="india_mobile",
                ttft_ms=820,
                interruption_rubric_score=4,
                transcript_accuracy_score=4,
                voice_quality_mos=4,
                cost_cents=12,
                notes="Demo seed row",
            )
        )
        session.add(
            SpikeRunORM(
                runtime_provider="retell",
                call_id=call.id,
                test_number_category="india_mobile",
                ttft_ms=910,
                interruption_rubric_score=3,
                transcript_accuracy_score=4,
                voice_quality_mos=4,
                cost_cents=15,
                notes="Demo seed row",
            )
        )
        session.add(
            SpikeRunORM(
                runtime_provider="bolna",
                call_id=call.id,
                test_number_category="india_mobile",
                ttft_ms=1050,
                interruption_rubric_score=3,
                transcript_accuracy_score=3,
                voice_quality_mos=3,
                cost_cents=10,
                notes="Demo seed row",
            )
        )
        await session.commit()

    await engine.dispose()
    location = db_path if db_path else url
    print(f"SQLite dev database ready at {location}")
    print(f"DATABASE_URL={url}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bootstrap SQLite dev database")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing database and reseed demo data",
    )
    args = parser.parse_args()
    reset = args.reset or os.environ.get("BOOTSTRAP_RESET", "").lower() in {"1", "true", "yes"}
    asyncio.run(main(reset=reset))
