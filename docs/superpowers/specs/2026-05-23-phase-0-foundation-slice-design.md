# Phase 0 — Foundation Slice (Design Spec)

**Status:** Draft for review
**Date:** 2026-05-23
**Parent roadmap:** [2026-05-23-voxora-platform-roadmap.md](./2026-05-23-voxora-platform-roadmap.md)
**Scope:** Phase 0 only. Phases 1+ are out of scope for this document.

## 0. What this document is (and is not)

This is an **engineering design spec** for Phase 0. It describes what gets built, how the pieces fit together, the contracts between workstreams, and the criteria that mark Phase 0 as done.

It is **not** an implementation plan (task breakdown, ticket-level sequencing, owner assignments). That comes next via the writing-plans skill.

## 1. Goal & success definition

**Goal (from roadmap):** prove the whole stack works end-to-end before anything else gets built on it.

**Success definition:** a live demo in which one team member triggers an outbound call from the Next.js admin UI, the call goes out via Vobiz, an LLM agent answers via a managed runtime, the transcript streams live in the admin UI, the recording lands and plays back, the full request is observable as a distributed trace in Grafana, a cross-cloud Postgres failover is executed mid-session and a subsequent call still succeeds, and the runtime-choice ADR is shown with the spike data behind it.

The seven explicit gates that make up this demo are listed in §10.

## 2. Locked decisions (from brainstorming)

| Decision | Locked value | Rationale |
|---|---|---|
| Cloud topology | **Multi-cloud k8s: GKE (GCP) + EKS (AWS)** | User chose multi-cloud from day 1 with explicit acknowledgement of the cost. Region: Mumbai (asia-south1 / ap-south-1). |
| Postgres topology | **Cloud SQL Postgres 16 primary (GCP) + RDS Postgres 16 async standby (AWS)** via logical replication | Real DR exercised in Phase 0; failover drill is a done-gate. |
| Observability | **Self-hosted OpenTelemetry → Tempo + Loki + Mimir on both clusters, federated via Grafana**; Sentry (managed) for exceptions | Cloud-neutral; consistent with self-host posture. |
| Backend framework | **FastAPI** + Python 3.13, uv-managed, ruff + mypy + pytest | From roadmap; pragmatic India SaaS default. |
| Database access | **SQLAlchemy 2.x async + Alembic** | Mature, matches FastAPI conventions. |
| Frontend framework | **Next.js 15 (App Router) + TypeScript strict + Tailwind v4 + shadcn/ui + TanStack Query** | Full admin UI from Phase 0 (user choice); foundation for Phase 2 builder. |
| API contract | **OpenAPI 3.1 emitted by FastAPI; typed client codegen for frontend** | Single source of truth between workstreams B and C. |
| IaC | **Terraform** (root `infra/` repo) | Industry-default, broad provider coverage. |
| CI/CD | **GitHub Actions → Artifact Registry + ECR → ArgoCD on both clusters** | GitOps; signed images (cosign). |
| Secrets | **GCP Secret Manager (primary) + AWS Secrets Manager (mirror)** consumed via External Secrets Operator with Workload Identity / IRSA | Zero secrets in repo or env files. |
| Object storage | **GCS (primary) → S3 (mirror)** via Storage Transfer Service | Recording durability across clouds. |
| Managed runtime | **Spike all three (Vapi, Retell, Bolna), then commit** via an ADR | User chose to de-risk the choice rather than pick blind. |
| LLM provider | **Whatever each runtime's default is during the spike**; explicit LLM adapter deferred to Phase 2 | Avoids premature commitment; spike measures realistic conditions. |
| Auth | **None in Phase 0** — internal-only ingress via Cloudflare WAF IP allowlist; auth boundary placeholder at Next.js layout level | Phase 1 will add Clerk or Supabase Auth at that boundary. |
| Tenancy | **Single-tenant (Voxora itself is the only tenant)** | Multi-tenant is Phase 1. |
| Execution mode | **Three parallel workstreams (A=Infra, B=Backend, C=Frontend) from week 1** | Funded team of 4+; matches heavy infra commitment. |

### Roadmap-update flag
Phase 0 has grown materially from the roadmap's original scope. The roadmap doc ([roadmap §4 Phase 0](./2026-05-23-voxora-platform-roadmap.md)) lists Phase 0 sub-deliverables as a small set; this spec adds multi-cloud k8s, self-hosted observability, cross-cloud DB DR, and a full Next.js admin UI. The roadmap should be updated with a brief note pointing at this spec for the actual Phase 0 scope.

## 3. Architecture overview

### 3.1 Components

- **Vobiz** — telephony layer. Voxora has a Vobiz partner agreement, so Phase 0 uses a dedicated sub-account, one purchased India DID, and one Vobiz Application whose Answer URL points at our backend's `/webhooks/vobiz/answer`.
- **Backend (FastAPI)** — call lifecycle, REST API, webhooks, adapter implementations. Stateless pods, horizontally scalable.
- **Postgres** — Cloud SQL (GCP, primary) + RDS (AWS, async standby). Schema owned by backend via Alembic.
- **Object storage** — GCS primary, S3 mirror via Storage Transfer Service (hourly).
- **Next.js Admin UI** — operator surface. SSR + RSC for static views, client components for trigger form and SSE transcript stream. Stateless pods on both clusters.
- **Observability** — OTel SDKs in backend + frontend → OTel Collector DaemonSet on each cluster → Tempo (traces) + Loki (logs) + Mimir (metrics), object-store backed for long-term retention. Grafana federated across both clusters. Sentry (managed) for exceptions.
- **Ingress** — Cloudflare in front of both clusters with health-checked weighted DNS; WAF rules locked to corporate IP allowlist (no public access in Phase 0).

### 3.2 End-to-end call flow

```
[Operator]  click "Call +91..." in Next.js Admin
    │
    ▼ POST /api/calls
[FastAPI /api/calls]
    │ create Call(status=initiated)
    │ TelephonyAdapter.start_outbound_call(...)
    ▼
[VobizTelephonyAdapter] → Vobiz REST API: originate
    │
    ▼ Vobiz dials +91...; on answer:
Vobiz → POST /webhooks/vobiz/answer
    │
    ▼ handler returns VobizXML that bridges the call
    │ to the chosen AgentRuntimeAdapter's connect target
    │ (SIP for Vapi, <Stream> WS for Retell, Bolna-specific for Bolna)
    ▼
[Managed runtime] handles audio, STT, LLM, TTS, barge-in
    │
    │ per-turn events:
    ▼ runtime → POST /webhooks/runtime/{provider}/transcript
[FastAPI transcript handler] persist Turn; broadcast via SSE
    │
    ▼ on hangup:
Vobiz → POST /webhooks/vobiz/status (completed)
    │
    ▼ handler marks Call(status=completed); enqueues recording-fetch
Recording worker → Vobiz recording URL → GCS → mirror to S3
    │
    ▼ Recording row updated
[Operator] opens /calls/<id> → full transcript + recording playback
```

### 3.3 Key design property

The `AgentRuntimeAdapter` interface is the single point that hides which managed runtime is in use. Swapping a runtime = swapping one adapter file. This is the abstraction the Path A→B migration (Track B, post-switch) will exploit later to drop in a custom Pipecat/LiveKit pipeline over Vobiz `<Stream>`.

Similarly, `TelephonyAdapter` hides Vobiz behind an interface, leaving room for future telephony providers if commercial conditions ever change (this is unlikely given the partner agreement, but the abstraction costs nothing).

## 4. Domain model (Phase 0 only)

- **Call** — `id`, `to_number`, `from_number`, `runtime_provider` (enum: `vapi` | `retell` | `bolna`), `status` (enum: `initiated` | `ringing` | `in_progress` | `completed` | `failed` | `canceled`), `started_at`, `ended_at`, `duration_seconds`, `cost_estimate_cents`, `vobiz_call_sid`, `runtime_call_id`, `hardcoded_prompt_version`.
- **Turn** — `id`, `call_id` (FK), `speaker` (`agent` | `user`), `text`, `started_at_ms` (relative to call start), `confidence` (nullable).
- **Recording** — `id`, `call_id` (FK), `storage_uri_primary` (`gcs://...`), `storage_uri_mirror` (`s3://...`), `duration_seconds`, `mime_type`, `size_bytes`.
- **SpikeRun** — `id`, `runtime_provider`, `call_id` (FK), `test_number_category` (`india_landline` | `india_mobile` | `international`), `ttft_ms`, `interruption_rubric_score` (1-5), `transcript_accuracy_score` (1-5), `voice_quality_mos` (1-5), `cost_cents`, `notes`.
- **ADRDecision** — `id`, `decision_key` (e.g. `phase0-runtime-choice`), `chosen_value`, `alternatives_considered` (JSONB), `rationale_md`, `decided_at`, `decided_by`.

All tables get `created_at`, `updated_at`. Soft deletes are not used in Phase 0.

## 5. Adapter contracts

These interfaces are designed in workstream B during **week 1** and published before any implementation work begins. Workstreams A and C build against these contracts; mocks satisfy the contracts so A and C are not blocked on B's implementations.

### 5.1 TelephonyAdapter

```python
class TelephonyAdapter(Protocol):
    def start_outbound_call(
        self,
        to_number: str,
        from_number: str,
        answer_url: str,
        status_callback_url: str,
        custom_params: dict,
    ) -> str:  # returns provider_call_sid
        ...

    def hangup_call(self, provider_call_sid: str) -> None: ...

    def fetch_recording_url(self, provider_call_sid: str) -> str | None: ...

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool: ...

    def parse_answer_webhook(self, payload: dict) -> AnswerWebhookEvent: ...

    def parse_status_webhook(self, payload: dict) -> StatusWebhookEvent: ...

    def render_bridge_to_runtime_xml(
        self, runtime_connect_target: RuntimeConnectTarget
    ) -> str: ...
```

### 5.2 AgentRuntimeAdapter

```python
class AgentRuntimeAdapter(Protocol):
    def prepare_call(
        self, call_id: UUID, hardcoded_prompt: str, metadata: dict
    ) -> RuntimeConnectTarget: ...

    def verify_webhook_signature(self, headers: dict, raw_body: bytes) -> bool: ...

    def parse_transcript_event(self, payload: dict) -> TurnEvent: ...

    def parse_end_event(self, payload: dict) -> CallEndEvent: ...

    def estimate_cost(self, duration_seconds: int, model_metadata: dict) -> int:
        # returns cents
        ...
```

### 5.3 RuntimeConnectTarget

A discriminated union describing how Vobiz should bridge the call to the runtime:

- `SIPConnect(sip_uri, headers)` — used by Vapi-style runtimes.
- `WebSocketStream(stream_url, params)` — used by Retell-style runtimes; rendered as Vobiz `<Stream>`.
- `BolnaInboundBridge(...)` — Bolna-specific connect mode (filled in during spike).

### 5.4 Contract tests

Every adapter implementation must pass the same contract test suite. Suites use recorded webhook fixtures captured from real test calls.

## 6. REST API & webhook surface

### 6.1 REST (consumed by Next.js admin)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/calls` | Create + initiate an outbound call |
| `GET` | `/api/calls` | List calls (filter by runtime, status, date range) |
| `GET` | `/api/calls/{id}` | Call detail with turns + recording link |
| `GET` | `/api/calls/{id}/transcript/stream` | SSE live transcript stream |
| `GET` | `/api/recordings/{id}` | Signed-URL redirect (GCS, S3 fallback) |
| `POST` | `/api/spike/runs` | Record a spike-run scoring |
| `GET` | `/api/spike/summary` | Aggregated spike comparison |
| `GET` | `/healthz` | Liveness |
| `GET` | `/readyz` | Readiness (DB connectivity, replication lag check) |

### 6.2 Webhooks (consumed by Vobiz + runtimes)

| Method | Path | Source |
|---|---|---|
| `POST` | `/webhooks/vobiz/answer` | Vobiz Application Answer URL — returns VobizXML |
| `POST` | `/webhooks/vobiz/status` | Vobiz status callback |
| `POST` | `/webhooks/runtime/{provider}/transcript` | Per-runtime transcript event |
| `POST` | `/webhooks/runtime/{provider}/end` | Per-runtime end-of-call event |

All webhook endpoints have signature-verification middleware. Unsigned or invalid-signed requests return `401`.

### 6.3 OpenAPI contract

FastAPI emits `openapi.json` at build time; frontend regenerates a typed client on every CI run. A breaking diff between two consecutive `openapi.json` outputs fails CI and requires a co-signed PR from both workstream B and C owners.

## 7. Workstream A — Infra

### 7.1 Deliverables

**IaC (`infra/` Terraform monorepo, layered)**
- `infra/modules/` — reusable modules (cluster, db, bucket, secrets-sync).
- `infra/envs/staging/{gcp,aws}` and `infra/envs/prod/{gcp,aws}` — per-env wiring.
- `infra/shared/` — DNS, Cloudflare WAF, cross-cloud networking.

**GCP**
- GKE Autopilot, asia-south1.
- Cloud SQL Postgres 16, regional HA, private IP.
- GCS bucket (recordings), KMS-encrypted.
- Artifact Registry.
- Secret Manager.
- Workload Identity pool.
- IAP / Cloud Armor in front of admin UI ingress.

**AWS**
- EKS, ap-south-1, with Karpenter for node autoscaling.
- RDS Postgres 16 cross-cloud async standby (replicated from Cloud SQL via pglogical, both instances in Mumbai but in different clouds).
- S3 bucket (recordings mirror), KMS-encrypted.
- ECR.
- Secrets Manager.
- IRSA configured.
- ALB ingress.

**Cross-cloud**
- HA VPN: GCP HA VPN ↔ AWS Transit Gateway for private DB replication + private cluster-to-cluster service mesh.
- DNS: Cloudflare with health-checked weighted records pointing at both clusters.
- Object storage: Storage Transfer Service (hourly) for GCS → S3 recording mirror.

**Postgres replication**
- Logical replication slot on Cloud SQL.
- pglogical subscriber on RDS (or native logical replication if `wal_level=logical` is acceptable).
- Replication lag metric exported to Mimir; alert at > 30 s.
- **Failover runbook** committed at `runbooks/db-failover.md`; runbook is executed once in Phase 0 as a done-gate.

**Secrets**
- External Secrets Operator on both clusters.
- All app secrets owned in GCP Secret Manager; small sync job mirrors to AWS Secrets Manager.
- Pods consume secrets via mounted `ExternalSecret` resources; no env vars containing raw secrets.

**Observability**
- Prometheus + Mimir for metrics, object-store backed (GCS / S3 per cluster).
- Tempo for traces, object-store backed.
- Loki for logs, object-store backed.
- Grafana with federated data sources across both clusters (admin-only access via Cloudflare WAF).
- OTel Collector DaemonSet receives OTLP from apps, fans out to Tempo/Loki/Mimir.
- Sentry (managed SaaS) for unhandled exceptions.
- Blackbox Exporter synthetic monitors hitting `/healthz` from both clusters.

**CI/CD**
- GitHub Actions: lint → unit test → build container → cosign sign → push to AR + ECR.
- ArgoCD on both clusters watches the `deploy/` config repo and syncs manifests.
- PR merge to `main` → auto-deploy to staging in both clouds.
- Tagged release → manual approval → prod deploy in both clouds.

**Security baseline (CI gates)**
- `tflint`, `tfsec`, `checkov` on Terraform.
- `trivy` on container images.
- `gitleaks` for secret scanning.
- `cosign verify` on every pod admission via a `policy-controller` policy.

### 7.2 Exit criteria
1. Backend + frontend deployable to both clusters via one `git push`.
2. Cross-cloud Postgres replication lag observed < 5 s steady-state; failover drill executed and documented.
3. A request to the backend produces a distributed trace in Grafana Tempo, with logs (Loki) and metrics (Mimir) correlated by `trace_id`.
4. CI/CD pipeline green end-to-end.
5. All security baseline checks green (or accepted exceptions documented in an ADR).
6. SEV-1 runbooks committed: DB failover, cluster failover, certificate rotation, secret rotation.

## 8. Workstream B — Backend & Vobiz

### 8.1 Project layout

```
backend/
  pyproject.toml            # uv-managed, ruff + mypy + pytest
  src/voxora/
    api/                    # FastAPI routers: calls, recordings, spike, health
    webhooks/               # Vobiz + per-runtime webhook handlers
    domain/                 # pure-Python domain models + state machines
    adapters/
      telephony/
        base.py             # TelephonyAdapter Protocol
        vobiz.py            # VobizTelephonyAdapter
      runtime/
        base.py             # AgentRuntimeAdapter Protocol
        vapi.py
        retell.py
        bolna.py
    persistence/            # SQLAlchemy 2.x models + Alembic migrations
    workers/                # background jobs: recording-fetch, spike-aggregation
    observability/          # OTel setup, structured logger, Sentry init
    config.py               # pydantic-settings; no defaults for secrets
  tests/
    unit/                   # pure-function + adapter contract tests
    integration/            # testcontainers Postgres + recorded webhook fixtures
    e2e/                    # gated by VOXORA_E2E=1 — hits a real Vobiz test number
```

### 8.2 Webhook signature verification

Every webhook endpoint is protected by middleware that:
1. Looks up the relevant adapter (Vobiz for `/webhooks/vobiz/*`, runtime-specific for `/webhooks/runtime/{provider}/*`).
2. Calls `adapter.verify_webhook_signature(headers, raw_body)`.
3. Returns `401` on failure with no body content beyond a generic error code.

Signature verification is **not** an opt-in per handler; it is enforced at the middleware layer.

### 8.3 Recording pipeline

1. On `/webhooks/vobiz/status` (completed), enqueue a `fetch_recording` job (RQ or arq, decided in implementation plan).
2. Worker calls `TelephonyAdapter.fetch_recording_url`.
3. Streams the recording into GCS at `gs://voxora-recordings/{call_id}.mp3`.
4. GCS → S3 mirror happens out-of-band via Storage Transfer Service (hourly).
5. Updates `Recording` row.

### 8.4 Runtime spike methodology

- Single hardcoded prompt committed at `prompts/phase0-spike.md` (outbound sales discovery script).
- **10 calls per runtime** across three test-number categories (India landline, India mobile, international). Total 30 calls.
- Auto-captured per call: TTFT (from `start_outbound_call` → first agent `Turn`), per-turn latency from runtime metadata, total cost, recording duration.
- Manual rubric (entered via `/spike` admin UI): interruption-handling 1-5, transcript-accuracy 1-5, voice-quality MOS 1-5.
- **The rubric is committed before the first spike call**. Decision is the runtime with the highest weighted average across (TTFT, interruption, transcript accuracy, voice quality, cost). Weights are committed in the rubric file.
- Decision captured in `docs/adr/0001-phase0-runtime-choice.md` and mirrored to the `ADRDecision` table.
- Loser adapters stay in code, disabled in `config.py`, marked with a `# DEPRECATED-after-spike` comment.

### 8.5 Test strategy

- **Unit:** adapter contract tests every implementation must pass against fakes/recorded fixtures.
- **Integration:** real Postgres via testcontainers; webhook fixtures captured from real spike calls.
- **E2E:** one Playwright + backend test that triggers a real Vobiz call; gated by `VOXORA_E2E=1` so CI doesn't burn minutes per PR.
- **TDD required** for: `Call` status state machine, webhook signature verification, transcript turn ordering. **TDD not required** for: adapter HTTP glue (covered by contract tests + integration tests).

### 8.6 Exit criteria
1. Hardcoded-prompt outbound call works end-to-end through all three runtime adapters.
2. 30 spike calls completed; metrics persisted; ADR committed.
3. Webhook signatures verified for Vobiz + all three runtimes.
4. Recordings + turn-by-turn transcripts persisted for every call.
5. Adapter contract tests pass for all four adapters (Vobiz + 3 runtimes).
6. Backend deployed to both clusters by workstream A's pipeline.

## 9. Workstream C — Frontend

### 9.1 Project layout

```
frontend/
  package.json              # pnpm-managed
  next.config.ts            # App Router, standalone output for k8s container
  app/
    layout.tsx              # root layout, nav, TanStack Query provider, theme
    page.tsx                # call list
    calls/[id]/page.tsx     # call detail
    trigger/page.tsx        # make-a-call form
    spike/page.tsx          # 3-runtime comparison + ADR banner
  components/
    design-system/          # Button, Input, Select, Table, Card, Badge, Toast,
                            # Modal, Tabs, Skeleton, EmptyState, ErrorBoundary
    call/                   # CallStatusBadge, RuntimeBadge, TranscriptStream,
                            # RecordingPlayer, CallMetaPanel
    spike/                  # SpikeMetricsCard, SpikeComparisonTable,
                            # SpikeDecisionBanner
  lib/
    api-client.ts           # generated from backend OpenAPI
    sse.ts                  # EventSource helper for live transcript
    design-tokens.ts        # color/spacing/typography/radius/motion tokens
  tests/
    e2e/                    # Playwright happy-path
```

### 9.2 Design system seed

- **Tokens** as TypeScript constants in `lib/design-tokens.ts`, mirrored to Tailwind config.
- **Base components** documented in a minimal Storybook 8 build (no design tooling beyond that in Phase 0).
- **Brand pass deferred to Phase 2**; placeholder logo + colors acceptable in Phase 0.

### 9.3 Pages

1. `/` — call list table; columns: started_at, to_number, runtime, status, duration, cost; filters by runtime / status / date range.
2. `/calls/[id]` — three panels: meta, transcript (live SSE while in-progress, static after), recording player + download.
3. `/trigger` — form with E.164 phone validation, runtime selector (3 options during spike, one after), prompt selector; submit redirects to call detail for live view.
4. `/spike` — per-runtime metric cards, side-by-side comparison table, ADR decision banner when present.

### 9.4 Auth boundary placeholder

No auth in Phase 0. The Next.js `app/layout.tsx` wraps all routes in a placeholder `AuthBoundary` component that currently passes everything through but exists so Phase 1 can swap in Clerk or Supabase Auth at exactly one place.

### 9.5 Exit criteria
1. All four pages functional against the deployed backend.
2. Design tokens + base components documented in Storybook with usage rules.
3. OpenAPI-generated client type-checks against backend OpenAPI on every CI run.
4. Playwright trigger-call happy-path passes (gated by `VOXORA_E2E=1`).
5. Deployed to both clusters via workstream A's pipeline.
6. Lighthouse: performance > 90, accessibility > 95 on call list and call detail.

## 10. Convergence & Phase 0 Done Gates

### 10.1 Week-by-week convergence (4-person team: 1A, 2B, 1C)

| Week | Workstream A | Workstream B | Workstream C |
|---|---|---|---|
| 1 | Clusters up; networking; secrets baseline | Adapter interfaces designed; OpenAPI v0 published | Repo + Next.js skeleton; design tokens; mocks every endpoint |
| 2 | Cloud SQL + RDS up; replication configured; ArgoCD deployed | VobizTelephonyAdapter; webhook signature verification; first dial logged | Call list + detail against mocks; trigger form scaffolded |
| 3 | Observability stack live; first end-to-end trace | All 3 runtime adapters; spike harness; first real call answered | `/trigger` wired to real backend; SSE transcript live |
| 4 | CI/CD green end-to-end; cosign signing live | 30 spike calls executed; metrics in DB | `/spike` dashboard renders; recording playback works |
| 5 | DB failover drill executed; SEV-1 runbooks committed; security checks clean | ADR for runtime choice committed; loser adapters disabled; contract tests green | Storybook published; Playwright E2E green; Lighthouse passes |
| 6 | Joint demo dress-rehearsal; failover drill walk-through; SEV-1 runbook reviews; cost-allocation tag audit | Joint demo dress-rehearsal; ADR completion; contract-test gaps closed; remove disabled adapter code paths from hot paths | Joint demo dress-rehearsal; accessibility audit; Storybook polish; final Lighthouse pass; OpenAPI client regeneration verified |

### 10.2 Phase 0 done — the seven gates

In front of the whole team, one team member must:

1. **Trigger** an outbound call from the Next.js admin UI.
2. **Observe the call go out** via Vobiz, with the agent answering on the chosen runtime.
3. **Watch the transcript stream live** on the call detail page.
4. **Hang up; see the recording appear** and play it back.
5. **Open Grafana** and show the full distributed trace for that call (FastAPI spans + runtime metadata + DB queries) correlated with logs and metrics by `trace_id`.
6. **Trigger a planned Cloud SQL → RDS failover** (promote the AWS standby, demote the GCP primary, update connection strings via External Secrets rotation). Wait for the replication-lag and readiness probes to stabilise on the new primary, then trigger a fresh outbound call from the admin UI that completes end-to-end against the now-promoted RDS instance. In-flight calls during the failover window may be lost — that's acceptable in Phase 0; resilience for in-flight calls is a Track A item.
7. **Open `/spike`** and show the runtime decision with the ADR link.

**If any one of the seven steps fails, Phase 0 is not done.** No Phase 1 work begins on the trunk until all seven pass.

### 10.3 ADRs to produce in Phase 0

1. `0001-phase0-runtime-choice.md` — Vapi vs Retell vs Bolna decision.
2. `0002-multi-cloud-k8s-from-day-1.md` — record the multi-cloud commitment + accepted cost.
3. `0003-self-hosted-observability.md` — record the OTel + Tempo/Loki/Mimir stack choice.
4. `0004-cross-cloud-postgres-dr.md` — record the Cloud SQL → RDS pglogical topology.
5. `0005-openapi-as-contract.md` — record the FastAPI → typed-client codegen contract.
6. `0006-no-auth-in-phase-0.md` — record the deliberate exclusion + Phase 1 boundary placement.
7. `0007-three-workstream-execution.md` — record the parallel-from-day-1 execution decision.

## 11. Cross-cutting concerns established in Phase 0 (forever-defaults)

- **Trace correlation:** `trace_id` propagated through every layer (frontend → backend → adapter → webhook).
- **Webhook signature verification:** hard middleware, not per-handler.
- **Cost attribution:** Vobiz minutes + runtime cost attributed to the originating `Call` row.
- **Transactions + idempotency:** every Postgres write in an explicit transaction; documented retry/idempotency policy per write site.
- **Resilience:** every external API call (Vobiz, runtimes, storage, secrets) has circuit breaker + timeout + retry with exponential backoff + jitter.
- **ADRs:** committed for any architecturally consequential choice; mirrored to the `ADRDecision` DB table for in-app reference.
- **Secrets:** zero secrets in repo or env files; everything via External Secrets Operator with Workload Identity / IRSA.

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| All three runtimes fail the India-route latency bar | Spike happens by week 3. If all three fail, escalate to a Path B (custom Vobiz `<Stream>` + Pipecat) spike inside Phase 0 — accept Phase 0 slippage. |
| Cross-cloud Postgres replication lag breaks the failover drill | Pre-canned downgrade plan: drop multi-cloud DB DR to "managed Postgres in one cloud, snapshot backups to other" as a Track A item. Do not block Phase 0 on this. |
| Vobiz partner sub-account API has gaps for Voxora's own self-provisioning | Manual provisioning is acceptable in Phase 0 (Voxora is the only tenant). Proper auto-provisioning is Phase 1's responsibility. |
| OpenAPI contract drift between B and C | CI gate: every PR runs `openapi-diff`; breaking changes require a co-signed PR from both workstream owners. |
| Infra workstream slips and blocks B / C deploys | B and C deploy to local k3d / kind clusters as fallback during the gap; production-deploy parity is a week-6 buffer item. |
| Three-runtime spike becomes a vibes-driven decision | The ADR rubric (weights + scoring) is committed before the first spike call. Decision is mechanical from the scores. |
| Multi-cloud cost overruns Phase 0 budget | Cost-allocation tags + GCP/AWS budget alerts wired in week 1. Monthly burn rate is a tracked metric on the team dashboard. |
| Self-hosted observability stack itself becomes a SEV-1 source | A managed-fallback ADR is drafted but not enacted (Grafana Cloud trial sized in advance). If self-hosted observability causes more than two SEV-1s, the fallback is enacted. |

## 13. Out of scope for Phase 0 (explicit deferrals)

These items are explicitly **not** in Phase 0. They appear in the roadmap under later phases or post-switch tracks.

- Auth (Phase 1).
- Multi-tenancy beyond Voxora itself (Phase 1).
- Agent builder UI (Phase 2).
- RAG / knowledge base (Phase 2).
- Outbound campaigns / dialer (Phase 3).
- DND scrubbing against NCPR (Phase 4).
- CRM / calendar integrations (Phase 5).
- Analytics dashboards beyond the spike comparison (Phase 6).
- Billing (Phase 7).
- Custom Vobiz `<Stream>` + Pipecat/LiveKit runtime (Track B, post-switch — unless spike escalation forces it).
- Predictive dialer (Track B, post-switch).

## 14. Next steps after this spec is approved

1. Run the writing-plans skill to produce an implementation plan from this spec.
2. The implementation plan will break down the 6-week shape into tracked work items per workstream, with explicit owners and integration check-points.
3. Update the parent roadmap with a note pointing at this spec for Phase 0's actual scope.
