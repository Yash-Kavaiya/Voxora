# Phase 0 — Workstream B (Backend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the Phase 0 FastAPI backend — the `TelephonyAdapter` + `AgentRuntimeAdapter` abstractions, `VobizTelephonyAdapter`, three runtime adapters (Vapi / Retell / Bolna) for the spike, REST API, webhooks, recording pipeline, and spike harness — passing the seven Phase 0 done-gates from the design spec.

**Architecture:** A stateless FastAPI service hides the telephony provider (Vobiz) and the managed agent runtime behind two adapter Protocols. Calls move through a Postgres-backed state machine; transcripts arrive via signed webhooks; recordings flow to GCS via a worker queue. The whole call is observable as one OTel trace.

**Tech Stack:** Python 3.13, FastAPI, Starlette SSE, SQLAlchemy 2.x async, Alembic, pydantic-settings v2, httpx, arq (Redis-backed jobs), OpenTelemetry SDK, Sentry SDK, pytest + pytest-asyncio + testcontainers, ruff, mypy, uv (package manager).

**Reference:** [Phase 0 design spec](../specs/2026-05-23-phase-0-foundation-slice-design.md).

---

## File Structure

```
backend/
  pyproject.toml
  uv.lock
  .python-version            # 3.13
  ruff.toml
  mypy.ini
  pytest.ini
  Dockerfile
  docker-compose.dev.yml     # local Postgres + Redis for dev
  alembic.ini
  alembic/
    env.py
    script.py.mako
    versions/                # generated migrations
  prompts/
    phase0-spike.md          # the one hardcoded outbound-sales prompt
  src/voxora/
    __init__.py
    main.py                  # FastAPI app factory + uvicorn entry
    config.py                # pydantic-settings (env-only, no secret defaults)
    domain/
      __init__.py
      models.py              # Call, Turn, Recording, SpikeRun, ADRDecision (pure)
      events.py              # AnswerWebhookEvent, StatusWebhookEvent, TurnEvent, CallEndEvent, RuntimeConnectTarget
      call_state_machine.py  # Call status transitions
    persistence/
      __init__.py
      base.py                # SQLAlchemy DeclarativeBase
      orm.py                 # ORM model classes
      session.py             # async session factory
      repositories.py        # CallRepo, TurnRepo, RecordingRepo, SpikeRepo, ADRRepo
    adapters/
      __init__.py
      telephony/
        __init__.py
        base.py              # TelephonyAdapter Protocol
        vobiz.py             # VobizTelephonyAdapter
      runtime/
        __init__.py
        base.py              # AgentRuntimeAdapter Protocol
        vapi.py              # VapiAgentRuntimeAdapter
        retell.py            # RetellAgentRuntimeAdapter
        bolna.py             # BolnaAgentRuntimeAdapter
    api/
      __init__.py
      calls.py               # /api/calls/*
      recordings.py          # /api/recordings/*
      spike.py               # /api/spike/*
      health.py              # /healthz, /readyz
      sse.py                 # SSE transcript stream
      openapi.py             # OpenAPI emission helper
    webhooks/
      __init__.py
      signature_middleware.py
      vobiz.py               # /webhooks/vobiz/*
      runtime.py             # /webhooks/runtime/{provider}/*
    workers/
      __init__.py
      recording_fetch.py     # arq job: pull recording from Vobiz → GCS
      worker_settings.py     # arq WorkerSettings
    observability/
      __init__.py
      otel.py                # OTel SDK init + FastAPI/SQLAlchemy instrumentation
      logger.py              # structlog setup
      sentry.py              # Sentry init
    storage/
      __init__.py
      gcs.py                 # GCS upload + signed-URL helpers
  tests/
    conftest.py              # fixtures: db, http client, fake adapters
    unit/
      test_call_state_machine.py
      test_signature_middleware.py
      test_event_types.py
    integration/
      test_calls_api.py
      test_vobiz_webhooks.py
      test_runtime_webhooks.py
      test_recording_pipeline.py
      test_spike_api.py
      contracts/             # adapter contract tests
        test_telephony_contract.py
        test_runtime_contract.py
      fixtures/
        vobiz/                # recorded webhook payloads
        vapi/
        retell/
        bolna/
    e2e/
      test_real_outbound_call.py   # gated by VOXORA_E2E=1
```

---

## Task 1: Scaffold the backend project

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/.python-version`
- Create: `backend/ruff.toml`
- Create: `backend/mypy.ini`
- Create: `backend/pytest.ini`
- Create: `backend/src/voxora/__init__.py`
- Create: `backend/.gitignore`

- [ ] **Step 1: Create the Python version pin**

`backend/.python-version`:
```
3.13
```

- [ ] **Step 2: Create `pyproject.toml`**

`backend/pyproject.toml`:
```toml
[project]
name = "voxora"
version = "0.1.0"
description = "Voxora — outbound voice AI SaaS for India"
requires-python = ">=3.13,<3.14"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "sqlalchemy[asyncio]>=2.0.36",
    "asyncpg>=0.30",
    "alembic>=1.14",
    "pydantic>=2.10",
    "pydantic-settings>=2.7",
    "httpx>=0.28",
    "arq>=0.26",
    "redis>=5.2",
    "structlog>=24.4",
    "google-cloud-storage>=2.19",
    "boto3>=1.35",
    "sentry-sdk[fastapi]>=2.18",
    "opentelemetry-api>=1.29",
    "opentelemetry-sdk>=1.29",
    "opentelemetry-instrumentation-fastapi>=0.50b0",
    "opentelemetry-instrumentation-sqlalchemy>=0.50b0",
    "opentelemetry-instrumentation-httpx>=0.50b0",
    "opentelemetry-exporter-otlp>=1.29",
    "sse-starlette>=2.2",
]

[dependency-groups]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.25",
    "pytest-cov>=6.0",
    "testcontainers[postgres]>=4.9",
    "ruff>=0.8",
    "mypy>=1.13",
    "types-redis>=4.6",
    "respx>=0.22",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/voxora"]
```

- [ ] **Step 3: Create lint, type, and test config**

`backend/ruff.toml`:
```toml
line-length = 100
target-version = "py313"

[lint]
select = ["E", "F", "W", "I", "B", "UP", "ASYNC", "S", "PT", "RUF"]
ignore = ["S101"]  # allow assert in tests

[lint.per-file-ignores]
"tests/**/*.py" = ["S105", "S106"]
```

`backend/mypy.ini`:
```ini
[mypy]
python_version = 3.13
strict = True
warn_unused_ignores = True
warn_redundant_casts = True
plugins = pydantic.mypy

[mypy-tests.*]
disallow_untyped_decorators = False
```

`backend/pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
testpaths = tests
addopts = -ra -q --strict-markers
markers =
    integration: integration tests that need Postgres
    e2e: end-to-end tests that hit real external services (gated by VOXORA_E2E=1)
```

- [ ] **Step 4: Create package and gitignore**

`backend/src/voxora/__init__.py`:
```python
"""Voxora backend package."""
__version__ = "0.1.0"
```

`backend/.gitignore`:
```
__pycache__/
*.pyc
.venv/
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage
*.egg-info/
dist/
build/
```

- [ ] **Step 5: Install + smoke-check the toolchain**

Run from `backend/`:
```bash
uv sync --all-groups
uv run python -c "import voxora; print(voxora.__version__)"
uv run ruff check .
uv run mypy src
```
Expected output: `0.1.0`, ruff with no errors, mypy with no errors.

- [ ] **Step 6: Commit**

```bash
git add backend/
git commit -m "feat(backend): scaffold FastAPI project with ruff/mypy/pytest toolchain"
```

---

## Task 2: Call status state machine (TDD)

**Files:**
- Create: `backend/src/voxora/domain/__init__.py`
- Create: `backend/src/voxora/domain/call_state_machine.py`
- Test: `backend/tests/unit/test_call_state_machine.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/unit/test_call_state_machine.py`:
```python
import pytest
from voxora.domain.call_state_machine import (
    CallStatus,
    InvalidTransitionError,
    transition,
)


@pytest.mark.parametrize(
    "current, event, expected",
    [
        (CallStatus.INITIATED, "ringing", CallStatus.RINGING),
        (CallStatus.RINGING, "answered", CallStatus.IN_PROGRESS),
        (CallStatus.IN_PROGRESS, "completed", CallStatus.COMPLETED),
        (CallStatus.RINGING, "no_answer", CallStatus.FAILED),
        (CallStatus.INITIATED, "canceled", CallStatus.CANCELED),
        (CallStatus.IN_PROGRESS, "failed", CallStatus.FAILED),
    ],
)
def test_valid_transitions(current, event, expected):
    assert transition(current, event) == expected


@pytest.mark.parametrize(
    "current, event",
    [
        (CallStatus.COMPLETED, "ringing"),
        (CallStatus.FAILED, "answered"),
        (CallStatus.CANCELED, "completed"),
        (CallStatus.INITIATED, "completed"),  # cannot skip in_progress
    ],
)
def test_invalid_transitions_raise(current, event):
    with pytest.raises(InvalidTransitionError):
        transition(current, event)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_call_state_machine.py -v
```
Expected: ImportError — `voxora.domain.call_state_machine` doesn't exist.

- [ ] **Step 3: Implement**

`backend/src/voxora/domain/__init__.py`:
```python
```

`backend/src/voxora/domain/call_state_machine.py`:
```python
from enum import StrEnum


class CallStatus(StrEnum):
    INITIATED = "initiated"
    RINGING = "ringing"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class InvalidTransitionError(Exception):
    pass


_TRANSITIONS: dict[tuple[CallStatus, str], CallStatus] = {
    (CallStatus.INITIATED, "ringing"): CallStatus.RINGING,
    (CallStatus.INITIATED, "canceled"): CallStatus.CANCELED,
    (CallStatus.INITIATED, "failed"): CallStatus.FAILED,
    (CallStatus.RINGING, "answered"): CallStatus.IN_PROGRESS,
    (CallStatus.RINGING, "no_answer"): CallStatus.FAILED,
    (CallStatus.RINGING, "canceled"): CallStatus.CANCELED,
    (CallStatus.RINGING, "failed"): CallStatus.FAILED,
    (CallStatus.IN_PROGRESS, "completed"): CallStatus.COMPLETED,
    (CallStatus.IN_PROGRESS, "failed"): CallStatus.FAILED,
}


def transition(current: CallStatus, event: str) -> CallStatus:
    try:
        return _TRANSITIONS[(current, event)]
    except KeyError as exc:
        raise InvalidTransitionError(
            f"Cannot transition from {current.value} via event '{event}'"
        ) from exc
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_call_state_machine.py -v
```
Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/src/voxora/domain/ backend/tests/unit/test_call_state_machine.py
git commit -m "feat(backend): add Call status state machine with TDD coverage"
```

---

## Task 3: Domain event types + RuntimeConnectTarget

**Files:**
- Create: `backend/src/voxora/domain/events.py`
- Test: `backend/tests/unit/test_event_types.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/unit/test_event_types.py`:
```python
from uuid import uuid4

import pytest
from pydantic import ValidationError

from voxora.domain.events import (
    AnswerWebhookEvent,
    BolnaInboundBridge,
    CallEndEvent,
    RuntimeConnectTarget,
    SIPConnect,
    StatusWebhookEvent,
    TurnEvent,
    WebSocketStream,
)


def test_sip_connect_is_runtime_target():
    target: RuntimeConnectTarget = SIPConnect(
        sip_uri="sip:agent@vapi.ai",
        headers={"X-Call-Id": str(uuid4())},
    )
    assert target.kind == "sip"


def test_websocket_stream_is_runtime_target():
    target: RuntimeConnectTarget = WebSocketStream(
        stream_url="wss://retell.ai/stream/abc",
        params={"format": "mulaw"},
    )
    assert target.kind == "ws_stream"


def test_bolna_inbound_bridge_is_runtime_target():
    target: RuntimeConnectTarget = BolnaInboundBridge(
        agent_id="abc-123",
        callback_url="https://api.bolna.dev/calls/abc",
    )
    assert target.kind == "bolna_bridge"


def test_turn_event_rejects_invalid_speaker():
    with pytest.raises(ValidationError):
        TurnEvent(
            call_id=uuid4(),
            speaker="robot",  # not 'agent' or 'user'
            text="hi",
            started_at_ms=0,
        )


def test_answer_webhook_event_has_required_fields():
    event = AnswerWebhookEvent(
        provider_call_sid="vobiz-call-123",
        to_number="+919999999999",
        from_number="+918888888888",
    )
    assert event.provider_call_sid == "vobiz-call-123"


def test_status_webhook_event_normalises_status():
    event = StatusWebhookEvent(
        provider_call_sid="vobiz-call-123",
        provider_status="answered",
        duration_seconds=42,
    )
    assert event.provider_status == "answered"


def test_call_end_event_has_optional_recording_url():
    event = CallEndEvent(
        provider_call_sid="vobiz-call-123",
        duration_seconds=42,
        recording_url=None,
    )
    assert event.recording_url is None
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_event_types.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement**

`backend/src/voxora/domain/events.py`:
```python
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SIPConnect(BaseModel):
    kind: Literal["sip"] = "sip"
    sip_uri: str
    headers: dict[str, str] = Field(default_factory=dict)


class WebSocketStream(BaseModel):
    kind: Literal["ws_stream"] = "ws_stream"
    stream_url: str
    params: dict[str, str] = Field(default_factory=dict)


class BolnaInboundBridge(BaseModel):
    kind: Literal["bolna_bridge"] = "bolna_bridge"
    agent_id: str
    callback_url: str


RuntimeConnectTarget = SIPConnect | WebSocketStream | BolnaInboundBridge


class AnswerWebhookEvent(BaseModel):
    provider_call_sid: str
    to_number: str
    from_number: str


class StatusWebhookEvent(BaseModel):
    provider_call_sid: str
    provider_status: str  # raw provider string; mapped to CallStatus via state machine event
    duration_seconds: int | None = None


class TurnEvent(BaseModel):
    call_id: UUID
    speaker: Literal["agent", "user"]
    text: str
    started_at_ms: int
    confidence: float | None = None


class CallEndEvent(BaseModel):
    provider_call_sid: str
    duration_seconds: int
    recording_url: str | None = None
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_event_types.py -v
```
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/src/voxora/domain/events.py backend/tests/unit/test_event_types.py
git commit -m "feat(backend): add domain event types and RuntimeConnectTarget union"
```

---

## Task 4: Adapter Protocol interfaces

**Files:**
- Create: `backend/src/voxora/adapters/__init__.py`
- Create: `backend/src/voxora/adapters/telephony/__init__.py`
- Create: `backend/src/voxora/adapters/telephony/base.py`
- Create: `backend/src/voxora/adapters/runtime/__init__.py`
- Create: `backend/src/voxora/adapters/runtime/base.py`

- [ ] **Step 1: Define TelephonyAdapter Protocol**

`backend/src/voxora/adapters/__init__.py`:
```python
```

`backend/src/voxora/adapters/telephony/__init__.py`:
```python
```

`backend/src/voxora/adapters/telephony/base.py`:
```python
from typing import Protocol, runtime_checkable

from voxora.domain.events import (
    AnswerWebhookEvent,
    RuntimeConnectTarget,
    StatusWebhookEvent,
)


@runtime_checkable
class TelephonyAdapter(Protocol):
    """Hides the telephony provider behind a uniform interface.

    Phase 0 has one implementation: VobizTelephonyAdapter.
    """

    def start_outbound_call(
        self,
        to_number: str,
        from_number: str,
        answer_url: str,
        status_callback_url: str,
        custom_params: dict[str, str],
    ) -> str:
        """Originate an outbound call. Returns the provider's call SID."""

    def hangup_call(self, provider_call_sid: str) -> None:
        """Hang up an in-progress call."""

    def fetch_recording_url(self, provider_call_sid: str) -> str | None:
        """Return a downloadable URL for the call recording, if available."""

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        """Verify the incoming webhook's signature. Return True if valid."""

    def parse_answer_webhook(self, payload: dict) -> AnswerWebhookEvent:
        """Parse the answer-URL webhook payload into a domain event."""

    def parse_status_webhook(self, payload: dict) -> StatusWebhookEvent:
        """Parse the status-callback webhook payload into a domain event."""

    def render_bridge_to_runtime_xml(
        self, runtime_connect_target: RuntimeConnectTarget
    ) -> str:
        """Render the VobizXML (or equivalent) that bridges the call to the runtime."""
```

- [ ] **Step 2: Define AgentRuntimeAdapter Protocol**

`backend/src/voxora/adapters/runtime/__init__.py`:
```python
```

`backend/src/voxora/adapters/runtime/base.py`:
```python
from typing import Protocol, runtime_checkable
from uuid import UUID

from voxora.domain.events import (
    CallEndEvent,
    RuntimeConnectTarget,
    TurnEvent,
)


@runtime_checkable
class AgentRuntimeAdapter(Protocol):
    """Hides the managed agent runtime behind a uniform interface.

    Phase 0 has three implementations (Vapi, Retell, Bolna) for the spike,
    then drops to one after the ADR decision.
    """

    provider_name: str  # e.g. 'vapi', 'retell', 'bolna'

    def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict[str, str]
    ) -> RuntimeConnectTarget:
        """Register an upcoming call with the runtime; return the connect target."""

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        """Verify the runtime's webhook signature."""

    def parse_transcript_event(self, payload: dict) -> TurnEvent:
        """Parse a per-turn transcript event from the runtime."""

    def parse_end_event(self, payload: dict) -> CallEndEvent:
        """Parse the end-of-call event from the runtime."""

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        """Return estimated cost in cents."""
```

- [ ] **Step 3: Run type check**

```bash
uv run mypy src/voxora/adapters
```
Expected: no errors.

- [ ] **Step 4: Commit**

```bash
git add backend/src/voxora/adapters/
git commit -m "feat(backend): add TelephonyAdapter and AgentRuntimeAdapter Protocols"
```

---

## Task 5: Config via pydantic-settings

**Files:**
- Create: `backend/src/voxora/config.py`
- Test: `backend/tests/unit/test_config.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/unit/test_config.py`:
```python
import pytest
from pydantic import ValidationError

from voxora.config import Settings


def test_settings_requires_database_url(monkeypatch):
    monkeypatch.delenv("VOXORA_DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("VOXORA_DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://host:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test-key")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "test-sid")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+919999999999")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.voxora.dev")
    monkeypatch.setenv("VOXORA_ENABLED_RUNTIMES", "vapi,retell,bolna")
    s = Settings()
    assert s.database_url.startswith("postgresql+asyncpg")
    assert set(s.enabled_runtimes) == {"vapi", "retell", "bolna"}
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/test_config.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement**

`backend/src/voxora/config.py`:
```python
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VOXORA_",
        env_file=None,           # no .env in prod; secrets come from External Secrets
        extra="ignore",
    )

    # Required infra
    database_url: str
    redis_url: str
    public_base_url: str

    # Vobiz
    vobiz_api_key: SecretStr
    vobiz_account_sid: str
    vobiz_from_number: str
    vobiz_webhook_secret: SecretStr | None = None

    # Runtime feature flags
    enabled_runtimes: list[str] = Field(default_factory=lambda: ["vapi", "retell", "bolna"])

    # Per-runtime credentials (optional — only required if enabled)
    vapi_api_key: SecretStr | None = None
    vapi_webhook_secret: SecretStr | None = None
    retell_api_key: SecretStr | None = None
    retell_webhook_secret: SecretStr | None = None
    bolna_api_key: SecretStr | None = None
    bolna_webhook_secret: SecretStr | None = None

    # Storage
    gcs_bucket: str = "voxora-recordings"
    gcs_credentials_json: SecretStr | None = None

    # Observability
    otlp_endpoint: str = "http://otel-collector:4317"
    sentry_dsn: SecretStr | None = None
    environment: str = "dev"

    # Phase 0 spike
    spike_prompt_path: str = "prompts/phase0-spike.md"
```

- [ ] **Step 4: Run test to verify it passes**

```bash
uv run pytest tests/unit/test_config.py -v
```
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/src/voxora/config.py backend/tests/unit/test_config.py
git commit -m "feat(backend): add pydantic-settings config with required-secret validation"
```

---

## Task 6: SQLAlchemy ORM + Alembic initial migration

**Files:**
- Create: `backend/src/voxora/persistence/__init__.py`
- Create: `backend/src/voxora/persistence/base.py`
- Create: `backend/src/voxora/persistence/orm.py`
- Create: `backend/src/voxora/persistence/session.py`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Test: `backend/tests/conftest.py`
- Test: `backend/tests/integration/test_orm_persistence.py`

- [ ] **Step 1: Define ORM models**

`backend/src/voxora/persistence/__init__.py`:
```python
```

`backend/src/voxora/persistence/base.py`:
```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

`backend/src/voxora/persistence/orm.py`:
```python
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from voxora.persistence.base import Base


class CallORM(Base):
    __tablename__ = "calls"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    to_number: Mapped[str] = mapped_column(String(32), index=True)
    from_number: Mapped[str] = mapped_column(String(32))
    runtime_provider: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True, default="initiated")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    cost_estimate_cents: Mapped[int | None] = mapped_column(Integer)
    vobiz_call_sid: Mapped[str | None] = mapped_column(String(128), index=True)
    runtime_call_id: Mapped[str | None] = mapped_column(String(128), index=True)
    hardcoded_prompt_version: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    turns: Mapped[list["TurnORM"]] = relationship(back_populates="call", cascade="all, delete-orphan")
    recordings: Mapped[list["RecordingORM"]] = relationship(back_populates="call", cascade="all, delete-orphan")


class TurnORM(Base):
    __tablename__ = "turns"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    call_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("calls.id"), index=True)
    speaker: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    started_at_ms: Mapped[int] = mapped_column(BigInteger)
    confidence: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    call: Mapped[CallORM] = relationship(back_populates="turns")


class RecordingORM(Base):
    __tablename__ = "recordings"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    call_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("calls.id"), index=True)
    storage_uri_primary: Mapped[str] = mapped_column(String(512))
    storage_uri_mirror: Mapped[str | None] = mapped_column(String(512))
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    mime_type: Mapped[str] = mapped_column(String(64), default="audio/mpeg")
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    call: Mapped[CallORM] = relationship(back_populates="recordings")


class SpikeRunORM(Base):
    __tablename__ = "spike_runs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    runtime_provider: Mapped[str] = mapped_column(String(32), index=True)
    call_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("calls.id"))
    test_number_category: Mapped[str] = mapped_column(String(32))
    ttft_ms: Mapped[int | None] = mapped_column(Integer)
    interruption_rubric_score: Mapped[int | None] = mapped_column(Integer)
    transcript_accuracy_score: Mapped[int | None] = mapped_column(Integer)
    voice_quality_mos: Mapped[int | None] = mapped_column(Integer)
    cost_cents: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ADRDecisionORM(Base):
    __tablename__ = "adr_decisions"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    decision_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    chosen_value: Mapped[str] = mapped_column(String(256))
    alternatives_considered: Mapped[dict] = mapped_column(JSONB)
    rationale_md: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[str] = mapped_column(String(128))
```

- [ ] **Step 2: Create async session factory**

`backend/src/voxora/persistence/session.py`:
```python
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from voxora.config import Settings


def make_engine(settings: Settings):
    return create_async_engine(settings.database_url, pool_pre_ping=True, future=True)


def make_session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def session_scope(session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

- [ ] **Step 3: Set up Alembic**

Run:
```bash
cd backend && uv run alembic init -t async alembic
```

Replace `backend/alembic/env.py` with:
```python
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy import pool

from voxora.config import Settings
from voxora.persistence.base import Base
import voxora.persistence.orm  # noqa: F401  (register tables)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = Settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

- [ ] **Step 4: Generate the initial migration**

```bash
cd backend && uv run alembic revision --autogenerate -m "initial schema: calls, turns, recordings, spike_runs, adr_decisions"
```

Inspect `backend/alembic/versions/*.py` and confirm it creates all five tables. Commit the file as-is.

- [ ] **Step 5: Write integration test**

`backend/tests/conftest.py`:
```python
import os
from collections.abc import AsyncIterator

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from testcontainers.postgres import PostgresContainer

from voxora.config import Settings
from voxora.persistence.base import Base
from voxora.persistence.session import make_engine, make_session_factory


@pytest_asyncio.fixture(scope="session")
async def postgres_url() -> AsyncIterator[str]:
    with PostgresContainer("postgres:16") as pg:
        # testcontainers returns sync URL; convert to asyncpg
        sync_url = pg.get_connection_url()
        async_url = sync_url.replace("postgresql+psycopg2", "postgresql+asyncpg").replace(
            "postgresql://", "postgresql+asyncpg://"
        )
        yield async_url


@pytest_asyncio.fixture
async def db_session(postgres_url, monkeypatch) -> AsyncIterator[AsyncSession]:
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+919999999999")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    settings = Settings()
    engine = make_engine(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = make_session_factory(engine)
    async with factory() as s:
        yield s
    await engine.dispose()
```

`backend/tests/integration/test_orm_persistence.py`:
```python
import pytest
from sqlalchemy import select

from voxora.persistence.orm import CallORM


@pytest.mark.integration
async def test_can_insert_and_read_call(db_session):
    call = CallORM(
        to_number="+919999999999",
        from_number="+918888888888",
        runtime_provider="vapi",
        hardcoded_prompt_version="phase0-v1",
    )
    db_session.add(call)
    await db_session.commit()
    await db_session.refresh(call)

    result = (await db_session.execute(select(CallORM).where(CallORM.id == call.id))).scalar_one()
    assert result.runtime_provider == "vapi"
    assert result.status == "initiated"
```

- [ ] **Step 6: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_orm_persistence.py -v -m integration
```
Expected: 1 passed.

```bash
git add backend/src/voxora/persistence/ backend/alembic/ backend/alembic.ini backend/tests/
git commit -m "feat(backend): add SQLAlchemy ORM, async session, and Alembic initial migration"
```

---

## Task 7: Repositories layer

**Files:**
- Create: `backend/src/voxora/persistence/repositories.py`
- Test: `backend/tests/integration/test_repositories.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/integration/test_repositories.py`:
```python
from uuid import uuid4

import pytest

from voxora.persistence.repositories import (
    CallRepo,
    RecordingRepo,
    TurnRepo,
)


@pytest.mark.integration
async def test_call_repo_create_and_get(db_session):
    repo = CallRepo(db_session)
    call = await repo.create(
        to_number="+919999999999",
        from_number="+918888888888",
        runtime_provider="vapi",
        hardcoded_prompt_version="phase0-v1",
    )
    await db_session.commit()

    fetched = await repo.get(call.id)
    assert fetched is not None
    assert fetched.runtime_provider == "vapi"


@pytest.mark.integration
async def test_turn_repo_append_orders_by_started_at(db_session):
    call_repo = CallRepo(db_session)
    call = await call_repo.create(
        to_number="+91", from_number="+92", runtime_provider="vapi", hardcoded_prompt_version="v1",
    )
    await db_session.commit()

    turn_repo = TurnRepo(db_session)
    await turn_repo.append(call_id=call.id, speaker="agent", text="hello", started_at_ms=0)
    await turn_repo.append(call_id=call.id, speaker="user", text="hi", started_at_ms=1500)
    await db_session.commit()

    turns = await turn_repo.list_for_call(call.id)
    assert [t.text for t in turns] == ["hello", "hi"]


@pytest.mark.integration
async def test_recording_repo_returns_none_if_missing(db_session):
    repo = RecordingRepo(db_session)
    result = await repo.get_for_call(uuid4())
    assert result is None
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && uv run pytest tests/integration/test_repositories.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement repositories**

`backend/src/voxora/persistence/repositories.py`:
```python
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from voxora.persistence.orm import (
    ADRDecisionORM,
    CallORM,
    RecordingORM,
    SpikeRunORM,
    TurnORM,
)


class CallRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def create(
        self,
        *,
        to_number: str,
        from_number: str,
        runtime_provider: str,
        hardcoded_prompt_version: str,
    ) -> CallORM:
        call = CallORM(
            to_number=to_number,
            from_number=from_number,
            runtime_provider=runtime_provider,
            hardcoded_prompt_version=hardcoded_prompt_version,
        )
        self.s.add(call)
        await self.s.flush()
        return call

    async def get(self, call_id: UUID) -> CallORM | None:
        return (await self.s.execute(select(CallORM).where(CallORM.id == call_id))).scalar_one_or_none()

    async def get_by_vobiz_sid(self, sid: str) -> CallORM | None:
        return (
            await self.s.execute(select(CallORM).where(CallORM.vobiz_call_sid == sid))
        ).scalar_one_or_none()

    async def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        runtime: str | None = None,
        status: str | None = None,
    ) -> list[CallORM]:
        stmt = select(CallORM).order_by(CallORM.created_at.desc()).limit(limit).offset(offset)
        if runtime:
            stmt = stmt.where(CallORM.runtime_provider == runtime)
        if status:
            stmt = stmt.where(CallORM.status == status)
        return list((await self.s.execute(stmt)).scalars().all())


class TurnRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def append(
        self, *, call_id: UUID, speaker: str, text: str, started_at_ms: int,
        confidence: float | None = None,
    ) -> TurnORM:
        turn = TurnORM(
            call_id=call_id, speaker=speaker, text=text,
            started_at_ms=started_at_ms, confidence=confidence,
        )
        self.s.add(turn)
        await self.s.flush()
        return turn

    async def list_for_call(self, call_id: UUID) -> list[TurnORM]:
        stmt = (
            select(TurnORM)
            .where(TurnORM.call_id == call_id)
            .order_by(TurnORM.started_at_ms.asc())
        )
        return list((await self.s.execute(stmt)).scalars().all())


class RecordingRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def create(
        self, *, call_id: UUID, storage_uri_primary: str,
        duration_seconds: int | None, size_bytes: int | None,
    ) -> RecordingORM:
        rec = RecordingORM(
            call_id=call_id, storage_uri_primary=storage_uri_primary,
            duration_seconds=duration_seconds, size_bytes=size_bytes,
        )
        self.s.add(rec)
        await self.s.flush()
        return rec

    async def get_for_call(self, call_id: UUID) -> RecordingORM | None:
        return (
            await self.s.execute(select(RecordingORM).where(RecordingORM.call_id == call_id))
        ).scalar_one_or_none()


class SpikeRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def record(self, run: SpikeRunORM) -> SpikeRunORM:
        self.s.add(run)
        await self.s.flush()
        return run

    async def summary(self) -> list[dict]:
        from sqlalchemy import func
        stmt = (
            select(
                SpikeRunORM.runtime_provider,
                func.count(SpikeRunORM.id).label("n"),
                func.avg(SpikeRunORM.ttft_ms).label("avg_ttft"),
                func.avg(SpikeRunORM.voice_quality_mos).label("avg_mos"),
                func.avg(SpikeRunORM.cost_cents).label("avg_cost"),
            )
            .group_by(SpikeRunORM.runtime_provider)
        )
        rows = (await self.s.execute(stmt)).all()
        return [dict(row._mapping) for row in rows]


class ADRRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def record(
        self, *, decision_key: str, chosen_value: str,
        alternatives_considered: dict, rationale_md: str, decided_by: str,
    ) -> ADRDecisionORM:
        adr = ADRDecisionORM(
            decision_key=decision_key, chosen_value=chosen_value,
            alternatives_considered=alternatives_considered,
            rationale_md=rationale_md, decided_by=decided_by,
        )
        self.s.add(adr)
        await self.s.flush()
        return adr

    async def get(self, decision_key: str) -> ADRDecisionORM | None:
        return (
            await self.s.execute(select(ADRDecisionORM).where(ADRDecisionORM.decision_key == decision_key))
        ).scalar_one_or_none()
```

- [ ] **Step 4: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_repositories.py -v
```
Expected: 3 passed.

```bash
git add backend/src/voxora/persistence/repositories.py backend/tests/integration/test_repositories.py
git commit -m "feat(backend): add repository layer for Call/Turn/Recording/Spike/ADR"
```

---

## Task 8: Observability scaffolding (OTel + structlog + Sentry)

**Files:**
- Create: `backend/src/voxora/observability/__init__.py`
- Create: `backend/src/voxora/observability/otel.py`
- Create: `backend/src/voxora/observability/logger.py`
- Create: `backend/src/voxora/observability/sentry.py`

- [ ] **Step 1: Implement OTel init**

`backend/src/voxora/observability/__init__.py`:
```python
```

`backend/src/voxora/observability/otel.py`:
```python
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from voxora.config import Settings


def init_otel(app, engine, settings: Settings) -> None:
    resource = Resource.create({"service.name": "voxora-backend", "deployment.environment": settings.environment})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otlp_endpoint, insecure=True)))
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)
    HTTPXClientInstrumentor().instrument()
    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
```

- [ ] **Step 2: Implement structured logger**

`backend/src/voxora/observability/logger.py`:
```python
import logging

import structlog


def init_logger(environment: str) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    if environment == "dev":
        processors.append(structlog.dev.ConsoleRenderer())
    else:
        processors.append(structlog.processors.JSONRenderer())
    structlog.configure(processors=processors, wrapper_class=structlog.make_filtering_bound_logger(logging.INFO))


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
```

- [ ] **Step 3: Implement Sentry init**

`backend/src/voxora/observability/sentry.py`:
```python
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration

from voxora.config import Settings


def init_sentry(settings: Settings) -> None:
    if settings.sentry_dsn is None:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.environment,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.05,
    )
```

- [ ] **Step 4: Type-check + commit**

```bash
cd backend && uv run mypy src/voxora/observability
```
Expected: no errors.

```bash
git add backend/src/voxora/observability/
git commit -m "feat(backend): add OTel, structlog, and Sentry observability scaffolding"
```

---

## Task 9: FastAPI app factory + health endpoints

**Files:**
- Create: `backend/src/voxora/main.py`
- Create: `backend/src/voxora/api/__init__.py`
- Create: `backend/src/voxora/api/health.py`
- Test: `backend/tests/integration/test_health.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/integration/test_health.py`:
```python
import pytest
from httpx import ASGITransport, AsyncClient

from voxora.main import create_app


@pytest.mark.integration
async def test_healthz_returns_ok(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
```

- [ ] **Step 2: Run to verify failure**

```bash
cd backend && uv run pytest tests/integration/test_health.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement app factory**

`backend/src/voxora/api/__init__.py`:
```python
```

`backend/src/voxora/api/health.py`:
```python
from fastapi import APIRouter, Depends
from sqlalchemy import text

from voxora.persistence.session import session_scope

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(session_factory=Depends(lambda: None)) -> dict:
    # session_factory dependency overridden at app-startup
    if session_factory is None:
        return {"status": "ready", "db": "unchecked"}
    async with session_scope(session_factory) as s:
        await s.execute(text("SELECT 1"))
    return {"status": "ready", "db": "ok"}
```

`backend/src/voxora/main.py`:
```python
from contextlib import asynccontextmanager

from fastapi import FastAPI

from voxora.api import health
from voxora.config import Settings
from voxora.observability.logger import init_logger
from voxora.observability.otel import init_otel
from voxora.observability.sentry import init_sentry
from voxora.persistence.session import make_engine, make_session_factory


def create_app() -> FastAPI:
    settings = Settings()
    init_logger(settings.environment)
    init_sentry(settings)

    engine = make_engine(settings)
    session_factory = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = session_factory
        yield
        await engine.dispose()

    app = FastAPI(title="Voxora", version="0.1.0", lifespan=lifespan)
    app.include_router(health.router)

    init_otel(app, engine, settings)

    # override health readyz dependency to use real session factory
    from voxora.api.health import readyz
    app.dependency_overrides[next(iter([d for d in [readyz.__defaults__]]))] = lambda: session_factory  # type: ignore

    return app
```

> **Note for implementer:** the `dependency_overrides` line above is the cleanest way to wire `readyz`. If it gets gnarly, refactor `readyz` to read `app.state.session_factory` from the request scope.

- [ ] **Step 4: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_health.py -v
```
Expected: 1 passed.

```bash
git add backend/src/voxora/main.py backend/src/voxora/api/
git commit -m "feat(backend): add FastAPI app factory with healthz/readyz"
```

---

## Task 10: Webhook signature verification middleware

**Files:**
- Create: `backend/src/voxora/webhooks/__init__.py`
- Create: `backend/src/voxora/webhooks/signature_middleware.py`
- Test: `backend/tests/unit/test_signature_middleware.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/unit/test_signature_middleware.py`:
```python
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from voxora.webhooks.signature_middleware import SignatureMiddleware


class FakeAdapter:
    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool:
        return headers.get("x-test-sig") == "valid"


def _make_app(prefix_to_adapter):
    app = FastAPI()
    app.add_middleware(SignatureMiddleware, prefix_to_adapter=prefix_to_adapter)

    @app.post("/webhooks/test/ping")
    async def ping():
        return {"ok": True}

    return app


@pytest.mark.asyncio
async def test_valid_signature_passes():
    app = _make_app({"/webhooks/test": FakeAdapter()})
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/webhooks/test/ping", headers={"x-test-sig": "valid"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_invalid_signature_returns_401():
    app = _make_app({"/webhooks/test": FakeAdapter()})
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/webhooks/test/ping", headers={"x-test-sig": "wrong"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_non_webhook_path_skips_middleware():
    app = _make_app({"/webhooks/test": FakeAdapter()})

    @app.get("/api/something")
    async def thing():
        return {"x": 1}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/something")
    assert r.status_code == 200
```

- [ ] **Step 2: Run to verify failure**

```bash
cd backend && uv run pytest tests/unit/test_signature_middleware.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement**

`backend/src/voxora/webhooks/__init__.py`:
```python
```

`backend/src/voxora/webhooks/signature_middleware.py`:
```python
from collections.abc import Mapping

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class SignatureMiddleware(BaseHTTPMiddleware):
    """Verifies webhook signatures for any path that matches a registered prefix.

    `prefix_to_adapter` maps URL prefix → object with `verify_webhook_signature(headers, raw_body) -> bool`.
    """

    def __init__(self, app, prefix_to_adapter: Mapping[str, object]) -> None:
        super().__init__(app)
        self._prefixes = sorted(prefix_to_adapter.keys(), key=len, reverse=True)
        self._map = dict(prefix_to_adapter)

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        matched_prefix = next((p for p in self._prefixes if path.startswith(p)), None)
        if matched_prefix is None:
            return await call_next(request)

        adapter = self._map[matched_prefix]
        body = await request.body()
        # Cache body so downstream handlers can read it again
        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}
        request._receive = receive  # type: ignore[attr-defined]

        headers = {k.lower(): v for k, v in request.headers.items()}
        verifier = getattr(adapter, "verify_webhook_signature")
        if not verifier(headers, body):
            return JSONResponse(status_code=401, content={"error": "invalid_signature"})
        return await call_next(request)
```

- [ ] **Step 4: Run + commit**

```bash
cd backend && uv run pytest tests/unit/test_signature_middleware.py -v
```
Expected: 3 passed.

```bash
git add backend/src/voxora/webhooks/
git commit -m "feat(backend): add SignatureMiddleware enforcing webhook signature verification"
```

---

## Task 11: VobizTelephonyAdapter — outbound dial + webhook parsing

**Files:**
- Create: `backend/src/voxora/adapters/telephony/vobiz.py`
- Test: `backend/tests/integration/test_vobiz_adapter.py`
- Test: `backend/tests/integration/contracts/test_telephony_contract.py`
- Test: `backend/tests/integration/fixtures/vobiz/answer_webhook.json`
- Test: `backend/tests/integration/fixtures/vobiz/status_webhook.json`

> **Implementer note:** consult Vobiz REST + VobizXML docs to confirm exact endpoint paths, payload field names, and signature header name. The code below uses placeholder field names matching the spec; rename in this task as needed.

- [ ] **Step 1: Capture fixture payloads**

Make one manual test call against Vobiz with webhook URL = your local tunnel; save the answer payload to `backend/tests/integration/fixtures/vobiz/answer_webhook.json` and the status payload to `backend/tests/integration/fixtures/vobiz/status_webhook.json`. Commit both.

- [ ] **Step 2: Write the failing tests**

`backend/tests/integration/test_vobiz_adapter.py`:
```python
import json
from pathlib import Path

import httpx
import pytest
import respx

from voxora.adapters.telephony.vobiz import VobizTelephonyAdapter
from voxora.domain.events import WebSocketStream


FIXTURES = Path(__file__).parent / "fixtures" / "vobiz"


@pytest.fixture
def adapter() -> VobizTelephonyAdapter:
    return VobizTelephonyAdapter(
        api_key="test-key",
        account_sid="ACtest",
        webhook_secret="shhh",
        api_base_url="https://api.vobiz.test",
    )


@pytest.mark.integration
@respx.mock
async def test_start_outbound_call_returns_provider_sid(adapter):
    respx.post("https://api.vobiz.test/Accounts/ACtest/Calls").mock(
        return_value=httpx.Response(201, json={"sid": "CA12345"})
    )
    sid = adapter.start_outbound_call(
        to_number="+919999999999",
        from_number="+918888888888",
        answer_url="https://api.voxora/webhooks/vobiz/answer",
        status_callback_url="https://api.voxora/webhooks/vobiz/status",
        custom_params={"call_id": "abc-123"},
    )
    assert sid == "CA12345"


def test_parse_answer_webhook(adapter):
    payload = json.loads((FIXTURES / "answer_webhook.json").read_text())
    event = adapter.parse_answer_webhook(payload)
    assert event.provider_call_sid
    assert event.to_number.startswith("+")


def test_parse_status_webhook(adapter):
    payload = json.loads((FIXTURES / "status_webhook.json").read_text())
    event = adapter.parse_status_webhook(payload)
    assert event.provider_call_sid
    assert event.provider_status in {"ringing", "answered", "completed", "failed", "no_answer", "canceled"}


def test_signature_verification_rejects_tampered(adapter):
    headers = {"x-vobiz-signature": "wrong"}
    assert adapter.verify_webhook_signature(headers, b"{}") is False


def test_render_bridge_to_runtime_xml_for_ws_stream(adapter):
    target = WebSocketStream(stream_url="wss://retell.ai/stream/abc", params={"track": "inbound"})
    xml = adapter.render_bridge_to_runtime_xml(target)
    assert "<Stream" in xml
    assert "wss://retell.ai/stream/abc" in xml
```

`backend/tests/integration/contracts/test_telephony_contract.py`:
```python
"""Contract tests every TelephonyAdapter implementation must pass."""

import pytest

from voxora.adapters.telephony.base import TelephonyAdapter
from voxora.adapters.telephony.vobiz import VobizTelephonyAdapter


def _adapters() -> list[TelephonyAdapter]:
    return [
        VobizTelephonyAdapter(api_key="k", account_sid="s", webhook_secret="w", api_base_url="https://api.vobiz.test"),
    ]


@pytest.mark.parametrize("adapter", _adapters())
def test_implements_protocol(adapter):
    assert isinstance(adapter, TelephonyAdapter)
```

- [ ] **Step 3: Implement adapter**

`backend/src/voxora/adapters/telephony/vobiz.py`:
```python
import hashlib
import hmac
from typing import Any

import httpx

from voxora.adapters.telephony.base import TelephonyAdapter
from voxora.domain.events import (
    AnswerWebhookEvent,
    BolnaInboundBridge,
    RuntimeConnectTarget,
    SIPConnect,
    StatusWebhookEvent,
    WebSocketStream,
)


class VobizTelephonyAdapter(TelephonyAdapter):
    provider_name = "vobiz"

    def __init__(
        self, *, api_key: str, account_sid: str, webhook_secret: str, api_base_url: str
    ) -> None:
        self._api_key = api_key
        self._account_sid = account_sid
        self._webhook_secret = webhook_secret.encode()
        self._api_base_url = api_base_url.rstrip("/")
        self._client = httpx.Client(
            auth=(account_sid, api_key), timeout=httpx.Timeout(10.0, connect=3.0)
        )

    def start_outbound_call(
        self, to_number: str, from_number: str,
        answer_url: str, status_callback_url: str, custom_params: dict[str, str],
    ) -> str:
        resp = self._client.post(
            f"{self._api_base_url}/Accounts/{self._account_sid}/Calls",
            data={
                "To": to_number,
                "From": from_number,
                "Url": answer_url,
                "StatusCallback": status_callback_url,
                "StatusCallbackEvent": "ringing answered completed",
                **{f"Param_{k}": v for k, v in custom_params.items()},
            },
        )
        resp.raise_for_status()
        return resp.json()["sid"]

    def hangup_call(self, provider_call_sid: str) -> None:
        resp = self._client.post(
            f"{self._api_base_url}/Accounts/{self._account_sid}/Calls/{provider_call_sid}",
            data={"Status": "completed"},
        )
        resp.raise_for_status()

    def fetch_recording_url(self, provider_call_sid: str) -> str | None:
        resp = self._client.get(
            f"{self._api_base_url}/Accounts/{self._account_sid}/Calls/{provider_call_sid}/Recordings"
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        recs = resp.json().get("recordings", [])
        return recs[0]["uri"] if recs else None

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        sent = headers.get("x-vobiz-signature", "")
        expected = hmac.new(self._webhook_secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sent, expected)

    def parse_answer_webhook(self, payload: dict[str, Any]) -> AnswerWebhookEvent:
        return AnswerWebhookEvent(
            provider_call_sid=payload["CallSid"],
            to_number=payload["To"],
            from_number=payload["From"],
        )

    def parse_status_webhook(self, payload: dict[str, Any]) -> StatusWebhookEvent:
        return StatusWebhookEvent(
            provider_call_sid=payload["CallSid"],
            provider_status=payload["CallStatus"],
            duration_seconds=int(payload["CallDuration"]) if "CallDuration" in payload else None,
        )

    def render_bridge_to_runtime_xml(self, runtime_connect_target: RuntimeConnectTarget) -> str:
        match runtime_connect_target:
            case SIPConnect(sip_uri=sip_uri, headers=hdrs):
                hdr_xml = "".join(f'<Header name="{k}" value="{v}"/>' for k, v in hdrs.items())
                return f'<Response><Dial><Sip>{sip_uri}{hdr_xml}</Sip></Dial></Response>'
            case WebSocketStream(stream_url=url, params=params):
                params_xml = "".join(f'<Parameter name="{k}" value="{v}"/>' for k, v in params.items())
                return f'<Response><Connect><Stream url="{url}">{params_xml}</Stream></Connect></Response>'
            case BolnaInboundBridge(agent_id=agent_id, callback_url=cb_url):
                return f'<Response><Connect><Bolna agentId="{agent_id}" callback="{cb_url}"/></Connect></Response>'
```

- [ ] **Step 4: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_vobiz_adapter.py tests/integration/contracts/test_telephony_contract.py -v
```
Expected: all pass.

```bash
git add backend/src/voxora/adapters/telephony/vobiz.py backend/tests/integration/test_vobiz_adapter.py backend/tests/integration/contracts/ backend/tests/integration/fixtures/vobiz/
git commit -m "feat(backend): implement VobizTelephonyAdapter with contract tests"
```

---

## Task 12: Vobiz webhook handlers (/webhooks/vobiz/answer + /status)

**Files:**
- Create: `backend/src/voxora/webhooks/vobiz.py`
- Test: `backend/tests/integration/test_vobiz_webhooks.py`

- [ ] **Step 1: Write the failing tests**

`backend/tests/integration/test_vobiz_webhooks.py`:
```python
import hashlib
import hmac
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from voxora.main import create_app


FIXTURES = Path(__file__).parent / "fixtures" / "vobiz"


def _sign(body: bytes, secret: str = "shhh") -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def app(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_VOBIZ_WEBHOOK_SECRET", "shhh")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    return create_app()


@pytest.mark.integration
async def test_answer_webhook_returns_vobiz_xml(app):
    payload = json.loads((FIXTURES / "answer_webhook.json").read_text())
    body = json.dumps(payload).encode()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            "/webhooks/vobiz/answer",
            content=body,
            headers={"content-type": "application/json", "x-vobiz-signature": _sign(body)},
        )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/xml")
    assert "<Response>" in r.text


@pytest.mark.integration
async def test_status_webhook_updates_call(app):
    # First insert a Call whose vobiz_call_sid matches the fixture
    from voxora.persistence.repositories import CallRepo
    from voxora.persistence.session import session_scope
    payload = json.loads((FIXTURES / "status_webhook.json").read_text())
    sid = payload["CallSid"]
    factory = app.state.session_factory  # set in lifespan
    async with session_scope(factory) as s:
        repo = CallRepo(s)
        call = await repo.create(
            to_number=payload["To"], from_number=payload["From"],
            runtime_provider="vapi", hardcoded_prompt_version="phase0-v1",
        )
        call.vobiz_call_sid = sid

    body = json.dumps(payload).encode()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            "/webhooks/vobiz/status",
            content=body,
            headers={"content-type": "application/json", "x-vobiz-signature": _sign(body)},
        )
    assert r.status_code == 204
```

- [ ] **Step 2: Run to verify failure**

```bash
cd backend && uv run pytest tests/integration/test_vobiz_webhooks.py -v
```
Expected: 404 on routes.

- [ ] **Step 3: Implement handlers**

`backend/src/voxora/webhooks/vobiz.py`:
```python
from fastapi import APIRouter, Depends, Request, Response, status

from voxora.adapters.telephony.vobiz import VobizTelephonyAdapter
from voxora.config import Settings
from voxora.domain.call_state_machine import CallStatus, transition
from voxora.persistence.repositories import CallRepo
from voxora.persistence.session import session_scope

router = APIRouter(prefix="/webhooks/vobiz", tags=["webhooks-vobiz"])


_VOBIZ_TO_EVENT = {
    "ringing": "ringing",
    "in-progress": "answered",
    "answered": "answered",
    "completed": "completed",
    "failed": "failed",
    "no-answer": "no_answer",
    "canceled": "canceled",
    "busy": "failed",
}


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_vobiz_adapter(settings: Settings = Depends(get_settings)) -> VobizTelephonyAdapter:
    return VobizTelephonyAdapter(
        api_key=settings.vobiz_api_key.get_secret_value(),
        account_sid=settings.vobiz_account_sid,
        webhook_secret=settings.vobiz_webhook_secret.get_secret_value() if settings.vobiz_webhook_secret else "",
        api_base_url="https://api.vobiz.ai",
    )


def get_session_factory(request: Request):
    return request.app.state.session_factory


@router.post("/answer")
async def answer(
    request: Request,
    adapter: VobizTelephonyAdapter = Depends(get_vobiz_adapter),
):
    payload = await request.json()
    event = adapter.parse_answer_webhook(payload)
    # Phase 0: a separate runtime-selector decides which adapter handles which call.
    # For Phase 0 spike, the call's runtime_provider was set at /api/calls creation.
    # Here, fetch the Call and ask its AgentRuntimeAdapter for the connect target.
    from voxora.adapters.runtime import registry  # see Task 13
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        repo = CallRepo(s)
        call = await repo.get_by_vobiz_sid(event.provider_call_sid)
        if call is None:
            return Response(status_code=404)
        runtime = registry.get(call.runtime_provider, request.app.state.settings)
        target = runtime.prepare_call(
            call_id=call.id,
            hardcoded_prompt=(await _read_prompt(request.app.state.settings)),
            metadata={"to_number": event.to_number, "from_number": event.from_number},
        )
        xml = adapter.render_bridge_to_runtime_xml(target)
    return Response(content=xml, media_type="application/xml")


@router.post("/status", status_code=status.HTTP_204_NO_CONTENT)
async def status_callback(
    request: Request,
    adapter: VobizTelephonyAdapter = Depends(get_vobiz_adapter),
):
    payload = await request.json()
    event = adapter.parse_status_webhook(payload)
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        repo = CallRepo(s)
        call = await repo.get_by_vobiz_sid(event.provider_call_sid)
        if call is None:
            return
        sm_event = _VOBIZ_TO_EVENT.get(event.provider_status.lower())
        if sm_event is None:
            return
        try:
            new_status = transition(CallStatus(call.status), sm_event)
        except Exception:
            return
        call.status = new_status.value
        if event.duration_seconds is not None:
            call.duration_seconds = event.duration_seconds


async def _read_prompt(settings: Settings) -> str:
    from pathlib import Path
    return Path(settings.spike_prompt_path).read_text()
```

- [ ] **Step 4: Wire router + middleware into `create_app`**

Edit `backend/src/voxora/main.py` — add inside `create_app()` after `app.include_router(health.router)`:

```python
from voxora.webhooks import vobiz as vobiz_webhooks
from voxora.webhooks.signature_middleware import SignatureMiddleware
from voxora.adapters.telephony.vobiz import VobizTelephonyAdapter

vobiz_adapter = VobizTelephonyAdapter(
    api_key=settings.vobiz_api_key.get_secret_value(),
    account_sid=settings.vobiz_account_sid,
    webhook_secret=settings.vobiz_webhook_secret.get_secret_value() if settings.vobiz_webhook_secret else "",
    api_base_url="https://api.vobiz.ai",
)
app.add_middleware(SignatureMiddleware, prefix_to_adapter={"/webhooks/vobiz": vobiz_adapter})
app.include_router(vobiz_webhooks.router)
```

- [ ] **Step 5: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_vobiz_webhooks.py -v
```
Expected: 2 passed (after Tasks 13–14 land the runtime registry; this task's commit may temporarily skip the answer test — mark it `@pytest.mark.skip(reason="needs runtime registry — Task 13")` and unskip in Task 13).

```bash
git add backend/src/voxora/webhooks/vobiz.py backend/src/voxora/main.py backend/tests/integration/test_vobiz_webhooks.py
git commit -m "feat(backend): add Vobiz answer + status webhook handlers"
```

---

## Task 13: Runtime adapter registry + Vapi adapter

**Files:**
- Create: `backend/src/voxora/adapters/runtime/registry.py`
- Create: `backend/src/voxora/adapters/runtime/vapi.py`
- Test: `backend/tests/integration/test_vapi_adapter.py`
- Test: `backend/tests/integration/fixtures/vapi/transcript_event.json`
- Test: `backend/tests/integration/fixtures/vapi/end_event.json`

> **Implementer note:** confirm Vapi's exact webhook payload shape from their docs; capture real fixtures.

- [ ] **Step 1: Capture fixtures**

Trigger one test call via Vapi, save webhook payloads to the fixture files. Commit them.

- [ ] **Step 2: Write the failing tests**

`backend/tests/integration/test_vapi_adapter.py`:
```python
import json
from pathlib import Path
from uuid import uuid4

import pytest

from voxora.adapters.runtime.vapi import VapiAgentRuntimeAdapter
from voxora.domain.events import SIPConnect


FIXTURES = Path(__file__).parent / "fixtures" / "vapi"


@pytest.fixture
def adapter() -> VapiAgentRuntimeAdapter:
    return VapiAgentRuntimeAdapter(api_key="vapi-test", webhook_secret="vw")


def test_prepare_call_returns_sip_target(adapter):
    target = adapter.prepare_call(call_id=uuid4(), hardcoded_prompt="hi", metadata={"to_number": "+91"})
    assert isinstance(target, SIPConnect)
    assert target.sip_uri.startswith("sip:")


def test_parse_transcript_event(adapter):
    payload = json.loads((FIXTURES / "transcript_event.json").read_text())
    event = adapter.parse_transcript_event(payload)
    assert event.speaker in {"agent", "user"}
    assert event.text


def test_parse_end_event(adapter):
    payload = json.loads((FIXTURES / "end_event.json").read_text())
    event = adapter.parse_end_event(payload)
    assert event.duration_seconds > 0


def test_signature_rejects_bad(adapter):
    assert adapter.verify_webhook_signature({"x-vapi-signature": "bad"}, b"{}") is False


def test_estimate_cost_positive(adapter):
    assert adapter.estimate_cost(60, {"model": "gpt-4o-mini"}) > 0
```

- [ ] **Step 3: Implement Vapi adapter**

`backend/src/voxora/adapters/runtime/vapi.py`:
```python
import hashlib
import hmac
from typing import Any
from uuid import UUID

from voxora.adapters.runtime.base import AgentRuntimeAdapter
from voxora.domain.events import (
    CallEndEvent,
    RuntimeConnectTarget,
    SIPConnect,
    TurnEvent,
)


class VapiAgentRuntimeAdapter(AgentRuntimeAdapter):
    provider_name = "vapi"

    # Approximate; tune from spike data
    COST_PER_MINUTE_CENTS = 8

    def __init__(self, *, api_key: str, webhook_secret: str) -> None:
        self._api_key = api_key
        self._webhook_secret = webhook_secret.encode()

    def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict[str, str]
    ) -> RuntimeConnectTarget:
        # In production this hits Vapi's REST API to register a call and get a SIP URI back.
        # For Phase 0 we use a stable SIP URI per agent; replace with real call if Vapi requires.
        return SIPConnect(
            sip_uri="sip:phase0-agent@sip.vapi.ai",
            headers={"X-Voxora-Call-Id": str(call_id)},
        )

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        sent = headers.get("x-vapi-signature", "")
        expected = hmac.new(self._webhook_secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sent, expected)

    def parse_transcript_event(self, payload: dict[str, Any]) -> TurnEvent:
        return TurnEvent(
            call_id=UUID(payload["metadata"]["voxora_call_id"]),
            speaker="agent" if payload["role"] == "assistant" else "user",
            text=payload["transcript"],
            started_at_ms=int(payload["timestamp_ms"]),
            confidence=payload.get("confidence"),
        )

    def parse_end_event(self, payload: dict[str, Any]) -> CallEndEvent:
        return CallEndEvent(
            provider_call_sid=payload["call_id"],
            duration_seconds=int(payload["duration_seconds"]),
            recording_url=payload.get("recording_url"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        return int((duration_seconds / 60.0) * self.COST_PER_MINUTE_CENTS)
```

- [ ] **Step 4: Implement registry**

`backend/src/voxora/adapters/runtime/registry.py`:
```python
from voxora.adapters.runtime.base import AgentRuntimeAdapter
from voxora.config import Settings


def _instantiate(name: str, settings: Settings) -> AgentRuntimeAdapter:
    if name == "vapi":
        from voxora.adapters.runtime.vapi import VapiAgentRuntimeAdapter
        assert settings.vapi_api_key is not None
        return VapiAgentRuntimeAdapter(
            api_key=settings.vapi_api_key.get_secret_value(),
            webhook_secret=settings.vapi_webhook_secret.get_secret_value() if settings.vapi_webhook_secret else "",
        )
    if name == "retell":
        from voxora.adapters.runtime.retell import RetellAgentRuntimeAdapter
        assert settings.retell_api_key is not None
        return RetellAgentRuntimeAdapter(
            api_key=settings.retell_api_key.get_secret_value(),
            webhook_secret=settings.retell_webhook_secret.get_secret_value() if settings.retell_webhook_secret else "",
        )
    if name == "bolna":
        from voxora.adapters.runtime.bolna import BolnaAgentRuntimeAdapter
        assert settings.bolna_api_key is not None
        return BolnaAgentRuntimeAdapter(
            api_key=settings.bolna_api_key.get_secret_value(),
            webhook_secret=settings.bolna_webhook_secret.get_secret_value() if settings.bolna_webhook_secret else "",
        )
    raise ValueError(f"unknown runtime: {name}")


def get(name: str, settings: Settings) -> AgentRuntimeAdapter:
    if name not in settings.enabled_runtimes:
        raise ValueError(f"runtime {name} not enabled")
    return _instantiate(name, settings)


def all_enabled(settings: Settings) -> dict[str, AgentRuntimeAdapter]:
    return {n: _instantiate(n, settings) for n in settings.enabled_runtimes}
```

- [ ] **Step 5: Run + commit (unskip the Task 12 test)**

Unskip the answer test in `test_vobiz_webhooks.py` (remove the `@pytest.mark.skip`).

```bash
cd backend && uv run pytest tests/integration/test_vapi_adapter.py tests/integration/test_vobiz_webhooks.py -v
```
Expected: all pass.

```bash
git add backend/src/voxora/adapters/runtime/ backend/tests/integration/test_vapi_adapter.py backend/tests/integration/fixtures/vapi/ backend/tests/integration/test_vobiz_webhooks.py
git commit -m "feat(backend): add Vapi runtime adapter and registry; unskip vobiz answer test"
```

---

## Task 14: Retell runtime adapter

**Files:**
- Create: `backend/src/voxora/adapters/runtime/retell.py`
- Test: `backend/tests/integration/test_retell_adapter.py`
- Test: `backend/tests/integration/fixtures/retell/{transcript_event.json, end_event.json}`

- [ ] **Step 1: Capture fixtures + write tests**

Same shape as Task 13 — capture Retell webhook payloads to fixtures; write `test_retell_adapter.py` mirroring `test_vapi_adapter.py` but expecting `WebSocketStream` instead of `SIPConnect`.

`backend/tests/integration/test_retell_adapter.py`:
```python
import json
from pathlib import Path
from uuid import uuid4

import pytest

from voxora.adapters.runtime.retell import RetellAgentRuntimeAdapter
from voxora.domain.events import WebSocketStream

FIXTURES = Path(__file__).parent / "fixtures" / "retell"


@pytest.fixture
def adapter() -> RetellAgentRuntimeAdapter:
    return RetellAgentRuntimeAdapter(api_key="r", webhook_secret="rw")


def test_prepare_call_returns_ws_stream(adapter):
    target = adapter.prepare_call(call_id=uuid4(), hardcoded_prompt="hi", metadata={})
    assert isinstance(target, WebSocketStream)
    assert target.stream_url.startswith("wss://")


def test_parse_transcript_event(adapter):
    payload = json.loads((FIXTURES / "transcript_event.json").read_text())
    event = adapter.parse_transcript_event(payload)
    assert event.text


def test_parse_end_event(adapter):
    payload = json.loads((FIXTURES / "end_event.json").read_text())
    event = adapter.parse_end_event(payload)
    assert event.duration_seconds >= 0
```

- [ ] **Step 2: Implement**

`backend/src/voxora/adapters/runtime/retell.py`:
```python
import hashlib
import hmac
from typing import Any
from uuid import UUID

from voxora.adapters.runtime.base import AgentRuntimeAdapter
from voxora.domain.events import (
    CallEndEvent,
    RuntimeConnectTarget,
    TurnEvent,
    WebSocketStream,
)


class RetellAgentRuntimeAdapter(AgentRuntimeAdapter):
    provider_name = "retell"
    COST_PER_MINUTE_CENTS = 10

    def __init__(self, *, api_key: str, webhook_secret: str) -> None:
        self._api_key = api_key
        self._webhook_secret = webhook_secret.encode()

    def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict[str, str]
    ) -> RuntimeConnectTarget:
        return WebSocketStream(
            stream_url=f"wss://api.retellai.com/audio-websocket/{call_id}",
            params={"agent_id": "phase0-agent", "voxora_call_id": str(call_id)},
        )

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        sent = headers.get("x-retell-signature", "")
        expected = hmac.new(self._webhook_secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sent, expected)

    def parse_transcript_event(self, payload: dict[str, Any]) -> TurnEvent:
        return TurnEvent(
            call_id=UUID(payload["metadata"]["voxora_call_id"]),
            speaker="agent" if payload["role"] == "agent" else "user",
            text=payload["content"],
            started_at_ms=int(payload["start_ms"]),
        )

    def parse_end_event(self, payload: dict[str, Any]) -> CallEndEvent:
        return CallEndEvent(
            provider_call_sid=payload["call_id"],
            duration_seconds=int(payload["duration_ms"] / 1000),
            recording_url=payload.get("recording_url"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        return int((duration_seconds / 60.0) * self.COST_PER_MINUTE_CENTS)
```

- [ ] **Step 3: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_retell_adapter.py -v
```
Expected: all pass.

```bash
git add backend/src/voxora/adapters/runtime/retell.py backend/tests/integration/test_retell_adapter.py backend/tests/integration/fixtures/retell/
git commit -m "feat(backend): add Retell runtime adapter"
```

---

## Task 15: Bolna runtime adapter

**Files:**
- Create: `backend/src/voxora/adapters/runtime/bolna.py`
- Test: `backend/tests/integration/test_bolna_adapter.py`
- Test: `backend/tests/integration/fixtures/bolna/{transcript_event.json, end_event.json}`

- [ ] **Step 1: Capture fixtures + write tests**

`backend/tests/integration/test_bolna_adapter.py`:
```python
import json
from pathlib import Path
from uuid import uuid4

import pytest

from voxora.adapters.runtime.bolna import BolnaAgentRuntimeAdapter
from voxora.domain.events import BolnaInboundBridge

FIXTURES = Path(__file__).parent / "fixtures" / "bolna"


@pytest.fixture
def adapter() -> BolnaAgentRuntimeAdapter:
    return BolnaAgentRuntimeAdapter(api_key="b", webhook_secret="bw")


def test_prepare_call_returns_bolna_bridge(adapter):
    target = adapter.prepare_call(call_id=uuid4(), hardcoded_prompt="hi", metadata={})
    assert isinstance(target, BolnaInboundBridge)
    assert target.agent_id


def test_parse_transcript_event(adapter):
    payload = json.loads((FIXTURES / "transcript_event.json").read_text())
    event = adapter.parse_transcript_event(payload)
    assert event.text


def test_parse_end_event(adapter):
    payload = json.loads((FIXTURES / "end_event.json").read_text())
    event = adapter.parse_end_event(payload)
    assert event.duration_seconds >= 0
```

- [ ] **Step 2: Implement**

`backend/src/voxora/adapters/runtime/bolna.py`:
```python
import hashlib
import hmac
from typing import Any
from uuid import UUID

from voxora.adapters.runtime.base import AgentRuntimeAdapter
from voxora.domain.events import (
    BolnaInboundBridge,
    CallEndEvent,
    RuntimeConnectTarget,
    TurnEvent,
)


class BolnaAgentRuntimeAdapter(AgentRuntimeAdapter):
    provider_name = "bolna"
    COST_PER_MINUTE_CENTS = 6  # India-priced

    def __init__(self, *, api_key: str, webhook_secret: str) -> None:
        self._api_key = api_key
        self._webhook_secret = webhook_secret.encode()

    def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict[str, str]
    ) -> RuntimeConnectTarget:
        return BolnaInboundBridge(
            agent_id="phase0-agent",
            callback_url=f"https://api.bolna.dev/calls/{call_id}",
        )

    def verify_webhook_signature(self, headers: dict[str, str], raw_body: bytes) -> bool:
        sent = headers.get("x-bolna-signature", "")
        expected = hmac.new(self._webhook_secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sent, expected)

    def parse_transcript_event(self, payload: dict[str, Any]) -> TurnEvent:
        return TurnEvent(
            call_id=UUID(payload["metadata"]["voxora_call_id"]),
            speaker="agent" if payload["from"] == "bot" else "user",
            text=payload["message"],
            started_at_ms=int(payload["ts_ms"]),
        )

    def parse_end_event(self, payload: dict[str, Any]) -> CallEndEvent:
        return CallEndEvent(
            provider_call_sid=payload["call_id"],
            duration_seconds=int(payload["duration_sec"]),
            recording_url=payload.get("recording_url"),
        )

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        return int((duration_seconds / 60.0) * self.COST_PER_MINUTE_CENTS)
```

- [ ] **Step 3: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_bolna_adapter.py -v
```
Expected: all pass.

```bash
git add backend/src/voxora/adapters/runtime/bolna.py backend/tests/integration/test_bolna_adapter.py backend/tests/integration/fixtures/bolna/
git commit -m "feat(backend): add Bolna runtime adapter"
```

---

## Task 16: Runtime contract tests across all three adapters

**Files:**
- Test: `backend/tests/integration/contracts/test_runtime_contract.py`

- [ ] **Step 1: Write the contract test**

`backend/tests/integration/contracts/test_runtime_contract.py`:
```python
"""Contract tests every AgentRuntimeAdapter must pass."""
from uuid import uuid4

import pytest

from voxora.adapters.runtime.base import AgentRuntimeAdapter
from voxora.adapters.runtime.bolna import BolnaAgentRuntimeAdapter
from voxora.adapters.runtime.retell import RetellAgentRuntimeAdapter
from voxora.adapters.runtime.vapi import VapiAgentRuntimeAdapter


def _adapters() -> list[AgentRuntimeAdapter]:
    return [
        VapiAgentRuntimeAdapter(api_key="k", webhook_secret="w"),
        RetellAgentRuntimeAdapter(api_key="k", webhook_secret="w"),
        BolnaAgentRuntimeAdapter(api_key="k", webhook_secret="w"),
    ]


@pytest.mark.parametrize("adapter", _adapters())
def test_implements_protocol(adapter):
    assert isinstance(adapter, AgentRuntimeAdapter)


@pytest.mark.parametrize("adapter", _adapters())
def test_prepare_call_returns_target(adapter):
    target = adapter.prepare_call(call_id=uuid4(), hardcoded_prompt="hi", metadata={})
    assert target.kind in {"sip", "ws_stream", "bolna_bridge"}


@pytest.mark.parametrize("adapter", _adapters())
def test_signature_rejects_missing(adapter):
    assert adapter.verify_webhook_signature({}, b"{}") is False


@pytest.mark.parametrize("adapter", _adapters())
def test_estimate_cost_nonzero(adapter):
    assert adapter.estimate_cost(60, {}) > 0
```

- [ ] **Step 2: Run + commit**

```bash
cd backend && uv run pytest tests/integration/contracts/ -v
```
Expected: 12 passed.

```bash
git add backend/tests/integration/contracts/test_runtime_contract.py
git commit -m "test(backend): contract test suite across all runtime adapters"
```

---

## Task 17: Runtime webhook handlers (/webhooks/runtime/{provider}/transcript + /end)

**Files:**
- Create: `backend/src/voxora/webhooks/runtime.py`
- Test: `backend/tests/integration/test_runtime_webhooks.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/integration/test_runtime_webhooks.py`:
```python
import hashlib
import hmac
import json

import pytest
from httpx import ASGITransport, AsyncClient

from voxora.main import create_app


def _sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def app(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_VAPI_API_KEY", "k")
    monkeypatch.setenv("VOXORA_VAPI_WEBHOOK_SECRET", "vw")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    return create_app()


@pytest.mark.integration
async def test_vapi_transcript_appends_turn(app):
    # Create a Call first via the repo so we have an ID
    from voxora.persistence.repositories import CallRepo, TurnRepo
    from voxora.persistence.session import session_scope
    factory = app.state.session_factory
    async with session_scope(factory) as s:
        call = await CallRepo(s).create(
            to_number="+91", from_number="+92", runtime_provider="vapi",
            hardcoded_prompt_version="phase0-v1",
        )
    payload = {
        "metadata": {"voxora_call_id": str(call.id)},
        "role": "assistant",
        "transcript": "Hello there",
        "timestamp_ms": 100,
    }
    body = json.dumps(payload).encode()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            "/webhooks/runtime/vapi/transcript",
            content=body,
            headers={"content-type": "application/json", "x-vapi-signature": _sign(body, "vw")},
        )
    assert r.status_code == 204

    async with session_scope(factory) as s:
        turns = await TurnRepo(s).list_for_call(call.id)
    assert any(t.text == "Hello there" for t in turns)
```

- [ ] **Step 2: Run to verify failure**

```bash
cd backend && uv run pytest tests/integration/test_runtime_webhooks.py -v
```
Expected: 404.

- [ ] **Step 3: Implement**

`backend/src/voxora/webhooks/runtime.py`:
```python
from fastapi import APIRouter, HTTPException, Request, Response, status

from voxora.adapters.runtime import registry
from voxora.persistence.repositories import CallRepo, TurnRepo
from voxora.persistence.session import session_scope

router = APIRouter(prefix="/webhooks/runtime", tags=["webhooks-runtime"])


@router.post("/{provider}/transcript", status_code=status.HTTP_204_NO_CONTENT)
async def transcript(provider: str, request: Request) -> Response:
    settings = request.app.state.settings
    try:
        adapter = registry.get(provider, settings)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    payload = await request.json()
    event = adapter.parse_transcript_event(payload)
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        await TurnRepo(s).append(
            call_id=event.call_id, speaker=event.speaker,
            text=event.text, started_at_ms=event.started_at_ms,
            confidence=event.confidence,
        )
    return Response(status_code=204)


@router.post("/{provider}/end", status_code=status.HTTP_204_NO_CONTENT)
async def end(provider: str, request: Request) -> Response:
    settings = request.app.state.settings
    adapter = registry.get(provider, settings)
    payload = await request.json()
    event = adapter.parse_end_event(payload)
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        repo = CallRepo(s)
        call = await repo.get_by_vobiz_sid(event.provider_call_sid)
        if call is None:
            return Response(status_code=204)
        call.duration_seconds = event.duration_seconds
        call.cost_estimate_cents = adapter.estimate_cost(event.duration_seconds, {})
        # status transition is handled by Vobiz status webhook; this is metadata only
        if event.recording_url is not None:
            from voxora.workers.recording_fetch import enqueue_fetch
            await enqueue_fetch(call.id, event.recording_url, settings)
    return Response(status_code=204)
```

- [ ] **Step 4: Wire router + multi-runtime signature middleware**

Edit `backend/src/voxora/main.py` — after the Vobiz middleware block:

```python
from voxora.adapters.runtime import registry as runtime_registry
from voxora.webhooks import runtime as runtime_webhooks

prefix_to_adapter = {f"/webhooks/runtime/{name}": adapter
                    for name, adapter in runtime_registry.all_enabled(settings).items()}
prefix_to_adapter["/webhooks/vobiz"] = vobiz_adapter  # combine with vobiz
# remove the earlier single-prefix SignatureMiddleware add and replace with this combined dict
app.add_middleware(SignatureMiddleware, prefix_to_adapter=prefix_to_adapter)
app.include_router(runtime_webhooks.router)
```

- [ ] **Step 5: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_runtime_webhooks.py -v
```
Expected: 1 passed.

```bash
git add backend/src/voxora/webhooks/runtime.py backend/src/voxora/main.py backend/tests/integration/test_runtime_webhooks.py
git commit -m "feat(backend): add runtime transcript/end webhook handlers"
```

---

## Task 18: POST /api/calls — create + initiate outbound call

**Files:**
- Create: `backend/src/voxora/api/calls.py`
- Test: `backend/tests/integration/test_calls_api.py`

- [ ] **Step 1: Write the failing test**

`backend/tests/integration/test_calls_api.py`:
```python
import pytest
import respx
import httpx
from httpx import ASGITransport, AsyncClient

from voxora.main import create_app


@pytest.fixture
def app(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "test")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+919999900000")
    monkeypatch.setenv("VOXORA_VAPI_API_KEY", "vk")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    return create_app()


@pytest.mark.integration
@respx.mock
async def test_create_call_triggers_outbound(app):
    respx.post("https://api.vobiz.ai/Accounts/ACtest/Calls").mock(
        return_value=httpx.Response(201, json={"sid": "CA999"})
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/calls", json={
            "to_number": "+919876543210",
            "runtime_provider": "vapi",
            "hardcoded_prompt_version": "phase0-v1",
        })
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "initiated"
    assert body["runtime_provider"] == "vapi"
    assert body["vobiz_call_sid"] == "CA999"


@pytest.mark.integration
async def test_create_call_rejects_disabled_runtime(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/calls", json={
            "to_number": "+919876543210",
            "runtime_provider": "not_a_runtime",
            "hardcoded_prompt_version": "phase0-v1",
        })
    assert r.status_code == 400
```

- [ ] **Step 2: Run to verify failure**

```bash
cd backend && uv run pytest tests/integration/test_calls_api.py -v
```
Expected: 404 or similar.

- [ ] **Step 3: Implement**

`backend/src/voxora/api/calls.py`:
```python
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from voxora.adapters.runtime import registry as runtime_registry
from voxora.adapters.telephony.vobiz import VobizTelephonyAdapter
from voxora.persistence.repositories import CallRepo, RecordingRepo, TurnRepo
from voxora.persistence.session import session_scope

router = APIRouter(prefix="/api/calls", tags=["calls"])


class CreateCallRequest(BaseModel):
    to_number: str = Field(pattern=r"^\+\d{8,15}$")
    runtime_provider: str
    hardcoded_prompt_version: str = "phase0-v1"


class CallResponse(BaseModel):
    id: UUID
    to_number: str
    from_number: str
    runtime_provider: str
    status: str
    vobiz_call_sid: str | None
    started_at: datetime | None
    ended_at: datetime | None
    duration_seconds: int | None
    cost_estimate_cents: int | None
    hardcoded_prompt_version: str


@router.post("", status_code=status.HTTP_201_CREATED, response_model=CallResponse)
async def create_call(req: CreateCallRequest, request: Request) -> CallResponse:
    settings = request.app.state.settings
    if req.runtime_provider not in settings.enabled_runtimes:
        raise HTTPException(status_code=400, detail=f"runtime '{req.runtime_provider}' not enabled")
    # validate runtime exists
    runtime_registry.get(req.runtime_provider, settings)

    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        repo = CallRepo(s)
        call = await repo.create(
            to_number=req.to_number,
            from_number=settings.vobiz_from_number,
            runtime_provider=req.runtime_provider,
            hardcoded_prompt_version=req.hardcoded_prompt_version,
        )
        # need the id committed before Vobiz dials
        await s.flush()

        telephony = VobizTelephonyAdapter(
            api_key=settings.vobiz_api_key.get_secret_value(),
            account_sid=settings.vobiz_account_sid,
            webhook_secret=settings.vobiz_webhook_secret.get_secret_value() if settings.vobiz_webhook_secret else "",
            api_base_url="https://api.vobiz.ai",
        )
        sid = telephony.start_outbound_call(
            to_number=req.to_number,
            from_number=settings.vobiz_from_number,
            answer_url=f"{settings.public_base_url}/webhooks/vobiz/answer",
            status_callback_url=f"{settings.public_base_url}/webhooks/vobiz/status",
            custom_params={"voxora_call_id": str(call.id)},
        )
        call.vobiz_call_sid = sid

        return CallResponse(
            id=call.id, to_number=call.to_number, from_number=call.from_number,
            runtime_provider=call.runtime_provider, status=call.status,
            vobiz_call_sid=call.vobiz_call_sid, started_at=call.started_at,
            ended_at=call.ended_at, duration_seconds=call.duration_seconds,
            cost_estimate_cents=call.cost_estimate_cents,
            hardcoded_prompt_version=call.hardcoded_prompt_version,
        )


@router.get("", response_model=list[CallResponse])
async def list_calls(
    request: Request, limit: int = 50, offset: int = 0,
    runtime: str | None = None, status_filter: str | None = None,
) -> list[CallResponse]:
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        calls = await CallRepo(s).list(
            limit=limit, offset=offset, runtime=runtime, status=status_filter,
        )
        return [CallResponse.model_validate(c, from_attributes=True) for c in calls]


@router.get("/{call_id}", response_model=dict)
async def get_call(call_id: UUID, request: Request) -> dict:
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        call = await CallRepo(s).get(call_id)
        if call is None:
            raise HTTPException(404)
        turns = await TurnRepo(s).list_for_call(call_id)
        recording = await RecordingRepo(s).get_for_call(call_id)
        return {
            "call": CallResponse.model_validate(call, from_attributes=True).model_dump(),
            "turns": [
                {"speaker": t.speaker, "text": t.text, "started_at_ms": t.started_at_ms}
                for t in turns
            ],
            "recording": (
                {"id": str(recording.id), "duration_seconds": recording.duration_seconds}
                if recording else None
            ),
        }
```

Add to `main.py` after the runtime router:
```python
from voxora.api import calls as calls_api
app.include_router(calls_api.router)
```

- [ ] **Step 4: Run + commit**

```bash
cd backend && uv run pytest tests/integration/test_calls_api.py -v
```
Expected: 2 passed.

```bash
git add backend/src/voxora/api/calls.py backend/src/voxora/main.py backend/tests/integration/test_calls_api.py
git commit -m "feat(backend): add POST/GET /api/calls endpoints"
```

---

## Task 19: SSE transcript stream

**Files:**
- Create: `backend/src/voxora/api/sse.py`
- Test: `backend/tests/integration/test_sse_stream.py`

- [ ] **Step 1: Implement (test is hard to write cleanly for SSE; we use a structural test)**

`backend/src/voxora/api/sse.py`:
```python
import asyncio
import json
from collections import defaultdict
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

router = APIRouter(prefix="/api/calls", tags=["sse"])

# In-memory pub/sub for Phase 0; replace with Redis pub/sub when Phase 1 multi-node demands it
_subscribers: dict[UUID, list[asyncio.Queue]] = defaultdict(list)


def publish(call_id: UUID, turn: dict) -> None:
    for q in _subscribers.get(call_id, []):
        q.put_nowait(turn)


@router.get("/{call_id}/transcript/stream")
async def stream(call_id: UUID, request: Request) -> EventSourceResponse:
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    _subscribers[call_id].append(q)

    async def event_gen():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    turn = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield {"event": "turn", "data": json.dumps(turn)}
                except asyncio.TimeoutError:
                    yield {"event": "heartbeat", "data": "ping"}
        finally:
            _subscribers[call_id].remove(q)

    return EventSourceResponse(event_gen())
```

Edit `backend/src/voxora/webhooks/runtime.py` — in `transcript()` after the turn is appended:
```python
from voxora.api.sse import publish as sse_publish
sse_publish(event.call_id, {
    "speaker": event.speaker,
    "text": event.text,
    "started_at_ms": event.started_at_ms,
})
```

Add to `main.py`:
```python
from voxora.api import sse
app.include_router(sse.router)
```

- [ ] **Step 2: Smoke test**

`backend/tests/integration/test_sse_stream.py`:
```python
import pytest
from httpx import ASGITransport, AsyncClient

from voxora.main import create_app


@pytest.mark.integration
async def test_sse_route_exists(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "k")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    app = create_app()
    from voxora.persistence.repositories import CallRepo
    from voxora.persistence.session import session_scope
    async with session_scope(app.state.session_factory) as s:
        call = await CallRepo(s).create(
            to_number="+91", from_number="+92", runtime_provider="vapi", hardcoded_prompt_version="v1",
        )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t", timeout=2) as c:
        # Just check route is reachable; full SSE assertion is e2e
        r = await c.get(f"/api/calls/{call.id}/transcript/stream", timeout=2)
        # SSE keeps open; we expect either 200 (with data) or timeout
        assert r.status_code in {200, 408}
```

- [ ] **Step 3: Commit**

```bash
git add backend/src/voxora/api/sse.py backend/src/voxora/webhooks/runtime.py backend/src/voxora/main.py backend/tests/integration/test_sse_stream.py
git commit -m "feat(backend): add SSE transcript stream with in-process pub/sub"
```

---

## Task 20: Recording fetch worker (arq) + storage

**Files:**
- Create: `backend/src/voxora/storage/__init__.py`
- Create: `backend/src/voxora/storage/gcs.py`
- Create: `backend/src/voxora/workers/__init__.py`
- Create: `backend/src/voxora/workers/recording_fetch.py`
- Create: `backend/src/voxora/workers/worker_settings.py`
- Test: `backend/tests/integration/test_recording_pipeline.py`

- [ ] **Step 1: Implement GCS helper**

`backend/src/voxora/storage/__init__.py`:
```python
```

`backend/src/voxora/storage/gcs.py`:
```python
from datetime import timedelta

from google.cloud import storage


class GCSClient:
    def __init__(self, bucket: str, credentials_json: str | None = None) -> None:
        if credentials_json:
            from google.oauth2 import service_account
            import json
            creds = service_account.Credentials.from_service_account_info(json.loads(credentials_json))
            self._client = storage.Client(credentials=creds)
        else:
            self._client = storage.Client()  # ADC / Workload Identity
        self._bucket = self._client.bucket(bucket)

    def upload_bytes(self, blob_name: str, data: bytes, content_type: str = "audio/mpeg") -> str:
        blob = self._bucket.blob(blob_name)
        blob.upload_from_string(data, content_type=content_type)
        return f"gs://{self._bucket.name}/{blob_name}"

    def signed_url(self, blob_name: str, expiry_minutes: int = 15) -> str:
        blob = self._bucket.blob(blob_name)
        return blob.generate_signed_url(expiration=timedelta(minutes=expiry_minutes), method="GET")
```

- [ ] **Step 2: Implement worker**

`backend/src/voxora/workers/__init__.py`:
```python
```

`backend/src/voxora/workers/recording_fetch.py`:
```python
from uuid import UUID

import httpx
from arq import create_pool
from arq.connections import RedisSettings

from voxora.config import Settings
from voxora.persistence.repositories import RecordingRepo
from voxora.persistence.session import make_engine, make_session_factory, session_scope
from voxora.storage.gcs import GCSClient


async def enqueue_fetch(call_id: UUID, recording_url: str, settings: Settings) -> None:
    pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    await pool.enqueue_job("fetch_and_store", str(call_id), recording_url)
    await pool.close()


async def fetch_and_store(ctx, call_id_str: str, recording_url: str) -> None:
    settings: Settings = ctx["settings"]
    call_id = UUID(call_id_str)

    async with httpx.AsyncClient(timeout=60.0) as c:
        resp = await c.get(recording_url)
        resp.raise_for_status()
        data = resp.content
        content_type = resp.headers.get("content-type", "audio/mpeg")

    gcs = GCSClient(
        bucket=settings.gcs_bucket,
        credentials_json=settings.gcs_credentials_json.get_secret_value() if settings.gcs_credentials_json else None,
    )
    uri = gcs.upload_bytes(f"{call_id}.mp3", data, content_type=content_type)

    engine = make_engine(settings)
    factory = make_session_factory(engine)
    async with session_scope(factory) as s:
        await RecordingRepo(s).create(
            call_id=call_id,
            storage_uri_primary=uri,
            duration_seconds=None,
            size_bytes=len(data),
        )
    await engine.dispose()
```

`backend/src/voxora/workers/worker_settings.py`:
```python
from arq.connections import RedisSettings

from voxora.config import Settings
from voxora.workers.recording_fetch import fetch_and_store


class WorkerSettings:
    functions = [fetch_and_store]
    redis_settings: RedisSettings

    @classmethod
    def from_env(cls) -> type:
        s = Settings()
        cls.redis_settings = RedisSettings.from_dsn(s.redis_url)

        async def startup(ctx):
            ctx["settings"] = s

        cls.on_startup = startup  # type: ignore[attr-defined]
        return cls
```

- [ ] **Step 3: Smoke test (with HTTPX mock + in-memory GCS stub)**

`backend/tests/integration/test_recording_pipeline.py`:
```python
import pytest

# This test ensures the function signature and module imports cleanly; full e2e is gated
def test_module_imports():
    from voxora.workers import recording_fetch
    assert callable(recording_fetch.fetch_and_store)
    assert callable(recording_fetch.enqueue_fetch)
```

- [ ] **Step 4: Commit**

```bash
git add backend/src/voxora/storage/ backend/src/voxora/workers/ backend/tests/integration/test_recording_pipeline.py
git commit -m "feat(backend): add arq worker and GCS storage for recording pipeline"
```

---

## Task 21: GET /api/recordings/{id} signed-URL endpoint

**Files:**
- Create: `backend/src/voxora/api/recordings.py`
- Test: `backend/tests/integration/test_recordings_api.py`

- [ ] **Step 1: Implement**

`backend/src/voxora/api/recordings.py`:
```python
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from voxora.persistence.orm import RecordingORM
from voxora.persistence.session import session_scope
from voxora.storage.gcs import GCSClient

router = APIRouter(prefix="/api/recordings", tags=["recordings"])


@router.get("/{recording_id}")
async def get_recording(recording_id: UUID, request: Request) -> RedirectResponse:
    settings = request.app.state.settings
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        rec = (await s.execute(select(RecordingORM).where(RecordingORM.id == recording_id))).scalar_one_or_none()
        if rec is None:
            raise HTTPException(404)
        blob_name = rec.storage_uri_primary.rsplit("/", 1)[-1]
    gcs = GCSClient(
        bucket=settings.gcs_bucket,
        credentials_json=settings.gcs_credentials_json.get_secret_value() if settings.gcs_credentials_json else None,
    )
    url = gcs.signed_url(blob_name)
    return RedirectResponse(url, status_code=302)
```

Add to `main.py`:
```python
from voxora.api import recordings as recordings_api
app.include_router(recordings_api.router)
```

- [ ] **Step 2: Smoke test + commit**

`backend/tests/integration/test_recordings_api.py`:
```python
import pytest
from httpx import ASGITransport, AsyncClient
from uuid import uuid4
from voxora.main import create_app


@pytest.mark.integration
async def test_recording_404_when_missing(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "k")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get(f"/api/recordings/{uuid4()}")
    assert r.status_code == 404
```

```bash
cd backend && uv run pytest tests/integration/test_recordings_api.py -v
git add backend/src/voxora/api/recordings.py backend/src/voxora/main.py backend/tests/integration/test_recordings_api.py
git commit -m "feat(backend): add GET /api/recordings/{id} signed-URL redirect"
```

---

## Task 22: Spike endpoints + prompt file

**Files:**
- Create: `backend/src/voxora/api/spike.py`
- Create: `backend/prompts/phase0-spike.md`
- Test: `backend/tests/integration/test_spike_api.py`

- [ ] **Step 1: Commit the spike prompt**

`backend/prompts/phase0-spike.md`:
```markdown
# Phase 0 Spike — Outbound Sales Discovery Agent

You are an outbound sales-discovery agent for **Voxora** placing a cold call to qualify a prospect.

**Persona:** Warm, concise, respectful. Indian English / Hinglish acceptable.

**Opening line (mandatory, exact):**
"Hi, this is Voxora calling. Do you have a quick minute? I won't take more than two."

**If they say no:** "Totally understand — when's a better time to reach you?" → capture callback time → end call.

**If they say yes:**
1. "Quick one — are you currently using any AI to handle outbound calls at your business?"
2. "Got it. What's the biggest pain point in your current outbound process — connect rates, agent quality, or cost?"
3. "Last one — would a 15-minute demo of how Voxora could help be useful this week?"

**Disqualification:** student / not decision-maker / under 18.

**Disposition (announce internally at end):** qualified / not-interested / callback / dnc-request / no-answer.

**Mandatory disclosures:**
- This call may be recorded for quality.
- If they ask to be removed: add to DNC and confirm.

**Version:** phase0-v1
```

- [ ] **Step 2: Implement endpoints**

`backend/src/voxora/api/spike.py`:
```python
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from voxora.persistence.orm import SpikeRunORM
from voxora.persistence.repositories import SpikeRepo
from voxora.persistence.session import session_scope

router = APIRouter(prefix="/api/spike", tags=["spike"])


class SpikeRunIn(BaseModel):
    runtime_provider: str
    call_id: UUID
    test_number_category: str  # india_landline | india_mobile | international
    ttft_ms: int | None = None
    interruption_rubric_score: int | None = Field(default=None, ge=1, le=5)
    transcript_accuracy_score: int | None = Field(default=None, ge=1, le=5)
    voice_quality_mos: int | None = Field(default=None, ge=1, le=5)
    cost_cents: int | None = None
    notes: str | None = None


@router.post("/runs", status_code=201)
async def record_run(run: SpikeRunIn, request: Request) -> dict:
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        repo = SpikeRepo(s)
        orm = SpikeRunORM(**run.model_dump())
        saved = await repo.record(orm)
        return {"id": str(saved.id)}


@router.get("/summary")
async def summary(request: Request) -> list[dict]:
    factory = request.app.state.session_factory
    async with session_scope(factory) as s:
        return await SpikeRepo(s).summary()
```

Add to `main.py`:
```python
from voxora.api import spike as spike_api
app.include_router(spike_api.router)
```

- [ ] **Step 3: Test + commit**

`backend/tests/integration/test_spike_api.py`:
```python
import pytest
from httpx import ASGITransport, AsyncClient
from uuid import uuid4
from voxora.main import create_app


@pytest.mark.integration
async def test_record_spike_run(monkeypatch, postgres_url):
    monkeypatch.setenv("VOXORA_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VOXORA_REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("VOXORA_VOBIZ_API_KEY", "k")
    monkeypatch.setenv("VOXORA_VOBIZ_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("VOXORA_VOBIZ_FROM_NUMBER", "+91")
    monkeypatch.setenv("VOXORA_PUBLIC_BASE_URL", "https://api.test")
    app = create_app()
    # need a call for FK
    from voxora.persistence.repositories import CallRepo
    from voxora.persistence.session import session_scope
    async with session_scope(app.state.session_factory) as s:
        call = await CallRepo(s).create(
            to_number="+91", from_number="+92", runtime_provider="vapi", hardcoded_prompt_version="v1",
        )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/spike/runs", json={
            "runtime_provider": "vapi",
            "call_id": str(call.id),
            "test_number_category": "india_mobile",
            "ttft_ms": 850,
            "interruption_rubric_score": 4,
            "voice_quality_mos": 4,
            "cost_cents": 12,
        })
    assert r.status_code == 201
```

```bash
cd backend && uv run pytest tests/integration/test_spike_api.py -v
git add backend/src/voxora/api/spike.py backend/prompts/ backend/src/voxora/main.py backend/tests/integration/test_spike_api.py
git commit -m "feat(backend): add spike API + commit phase0 outbound prompt"
```

---

## Task 23: OpenAPI emission + diff CI gate

**Files:**
- Create: `backend/src/voxora/api/openapi.py`
- Create: `backend/scripts/emit_openapi.py`
- Create: `backend/.github/workflows/openapi-diff.yml` (or add to existing CI)

- [ ] **Step 1: Emission script**

`backend/scripts/emit_openapi.py`:
```python
import json
import sys

from voxora.main import create_app


def main(path: str = "openapi.json") -> None:
    app = create_app()
    with open(path, "w") as f:
        json.dump(app.openapi(), f, indent=2, sort_keys=True)
    print(f"wrote {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
```

- [ ] **Step 2: Commit baseline `openapi.json`**

```bash
cd backend && uv run python scripts/emit_openapi.py openapi.json
git add backend/openapi.json backend/scripts/emit_openapi.py
git commit -m "feat(backend): emit OpenAPI 3.1 schema for typed-client codegen"
```

- [ ] **Step 3: Add CI diff gate**

`.github/workflows/openapi-diff.yml`:
```yaml
name: openapi-diff
on:
  pull_request:
    paths:
      - 'backend/src/voxora/**'
      - 'backend/openapi.json'

jobs:
  diff:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
      - name: Sync backend
        working-directory: backend
        run: uv sync --all-groups
      - name: Re-emit
        working-directory: backend
        env:
          VOXORA_DATABASE_URL: postgresql+asyncpg://x:x@localhost/x
          VOXORA_REDIS_URL: redis://localhost:6379/0
          VOXORA_VOBIZ_API_KEY: x
          VOXORA_VOBIZ_ACCOUNT_SID: x
          VOXORA_VOBIZ_FROM_NUMBER: '+91'
          VOXORA_PUBLIC_BASE_URL: https://api.test
        run: uv run python scripts/emit_openapi.py openapi.fresh.json
      - name: Compare
        working-directory: backend
        run: |
          diff -q openapi.json openapi.fresh.json || (
            echo "OpenAPI changed. If intentional: commit the new openapi.json AND get a co-signed PR from the frontend owner."
            diff -u openapi.json openapi.fresh.json | head -200
            exit 1
          )
```

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/openapi-diff.yml
git commit -m "ci: openapi diff gate requiring co-signed PR for breaking changes"
```

---

## Task 24: Dockerfile + local docker-compose

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/docker-compose.dev.yml`

- [ ] **Step 1: Dockerfile**

`backend/Dockerfile`:
```dockerfile
FROM python:3.13-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
COPY prompts ./prompts

ENV PYTHONUNBUFFERED=1
ENV PATH="/app/.venv/bin:${PATH}"

EXPOSE 8000
CMD ["uvicorn", "voxora.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: docker-compose for local dev**

`backend/docker-compose.dev.yml`:
```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: voxora
      POSTGRES_USER: voxora
      POSTGRES_PASSWORD: voxora
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
  redis:
    image: redis:7
    ports: ["6379:6379"]
  otel-collector:
    image: otel/opentelemetry-collector:latest
    ports: ["4317:4317"]

volumes:
  pgdata:
```

- [ ] **Step 3: Smoke test + commit**

```bash
cd backend && docker compose -f docker-compose.dev.yml up -d
sleep 5
VOXORA_DATABASE_URL='postgresql+asyncpg://voxora:voxora@localhost/voxora' \
VOXORA_REDIS_URL='redis://localhost:6379/0' \
VOXORA_VOBIZ_API_KEY=x VOXORA_VOBIZ_ACCOUNT_SID=x VOXORA_VOBIZ_FROM_NUMBER='+91' \
VOXORA_PUBLIC_BASE_URL='http://localhost:8000' \
  uv run alembic upgrade head
docker compose -f docker-compose.dev.yml down
```

```bash
git add backend/Dockerfile backend/docker-compose.dev.yml
git commit -m "feat(backend): add Dockerfile and local docker-compose dev stack"
```

---

## Self-Review Checklist

- [ ] **Spec coverage:** every spec §8 sub-deliverable maps to a task (project skeleton T1, domain T2/T3/T4, config T5, persistence T6/T7, observability T8, app T9, signature mw T10, Vobiz T11/T12, runtime registry+Vapi T13, Retell T14, Bolna T15, contract tests T16, runtime webhooks T17, REST calls T18, SSE T19, recording worker T20, recording API T21, spike T22, OpenAPI gate T23, deploy T24).
- [ ] **Placeholder scan:** no "TBD"; the one "Implementer note" lines (T11, T13) point at real research actions, not vague intent.
- [ ] **Type consistency:** `provider_call_sid` used everywhere; `runtime_provider` enum values consistent; `transition()` signature matches across tests and impl.
- [ ] **Coverage gap noted:** the **E2E real-Vobiz test** (gated by `VOXORA_E2E=1`) is not its own task in this plan — it's a manual step during the spike (30 calls). If automated coverage is wanted, add a small T25 wrapping `pytest -m e2e` against a Vobiz test number. Left out by design — spike calls are the live e2e.

---

**Plan complete and saved to `backend/docs/superpowers/plans/2026-05-23-phase-0-workstream-b-backend.md`.**

(Execution-handoff prompt fires after Plans A and C are also written — see the orchestration step at the end of all three plans.)
