"""SQLAlchemy ORM model definitions."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..domain.call_state_machine import CallStatus
from .base import Base


class CallORM(Base):
    __tablename__ = "calls"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    to_number: Mapped[str] = mapped_column(String(20), nullable=False)
    from_number: Mapped[str] = mapped_column(String(20), nullable=False)
    runtime_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=CallStatus.INITIATED.value,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_estimate_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vobiz_call_sid: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    runtime_call_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    hardcoded_prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    turns: Mapped[list["TurnORM"]] = relationship(back_populates="call", order_by="TurnORM.started_at_ms")
    recording: Mapped["RecordingORM | None"] = relationship(back_populates="call", uselist=False)


class TurnORM(Base):
    __tablename__ = "turns"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("calls.id"), nullable=False, index=True)
    speaker: Mapped[str] = mapped_column(String(10), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    started_at_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    call: Mapped["CallORM"] = relationship(back_populates="turns")


class RecordingORM(Base):
    __tablename__ = "recordings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("calls.id"), nullable=False, unique=True)
    storage_uri_primary: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_uri_mirror: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mime_type: Mapped[str] = mapped_column(String(50), default="audio/mpeg")
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    call: Mapped["CallORM"] = relationship(back_populates="recording")


class SpikeRunORM(Base):
    __tablename__ = "spike_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    runtime_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("calls.id"), nullable=False)
    test_number_category: Mapped[str] = mapped_column(String(30), nullable=False)
    ttft_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    interruption_rubric_score: Mapped[int] = mapped_column(Integer, nullable=False)
    transcript_accuracy_score: Mapped[int] = mapped_column(Integer, nullable=False)
    voice_quality_mos: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ADRDecisionORM(Base):
    __tablename__ = "adr_decisions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    decision_key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    chosen_value: Mapped[str] = mapped_column(String(200), nullable=False)
    alternatives_considered: Mapped[dict] = mapped_column(JSON, default=dict)
    rationale_md: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
