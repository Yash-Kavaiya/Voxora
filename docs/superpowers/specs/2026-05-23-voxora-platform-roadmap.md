# Voxora Platform Roadmap

**Status:** Draft for review
**Date:** 2026-05-23
**Document type:** Decomposition + sequencing roadmap (not an engineering design)
**Scope:** Full platform — from greenfield repo to production-grade SaaS with sustained parallel build

## 1. Purpose & how to read this document

This roadmap decomposes the Voxora platform into independent, shippable sub-projects and orders them. It is **not** an engineering design — each sub-project (each "phase" or "track item") will get its own design spec and implementation plan before code is written.

The roadmap exists because the platform-as-described spans 6–8 independent subsystems (telephony, agent builder, RAG, multi-agent orchestration, billing, compliance, analytics, GTM tooling). That is far too large for a single design spec, and trying to design it as one piece is how greenfield projects stall.

Use this document to:
- Pick the **next sub-project to spec and build**.
- Decide when to switch the team from sequential capability slices to parallel tracks.
- Hold scope discipline — anything not on this roadmap is out-of-scope until it is added here.

## 2. Locked constraints

These are the inputs the roadmap is built against. Changing any of them invalidates parts of the roadmap.

| Constraint | Value | Roadmap impact |
|---|---|---|
| Architecture path | **Hybrid A → B**: managed agent runtime (Vapi / Retell / Bolna) early; migrate critical voice paths to custom Vobiz WebSocket pipeline later | Path A→B migration is a defined Track B campaign, not an upfront rewrite |
| Team size | **Funded, 4+ people** | Real parallel tracks are possible after the spine stabilises |
| Timeline | **No hard deadline** — optimise for moat and quality | Phases sized by what is right, not what fits a date |
| Initial wedge | **Outbound lead-qualification & sales (India)** | DND/TRAI compliance, dialer, CRM and calendar integrations are early-roadmap concerns (Phases 3–5), not v2 features |
| Vobiz access | **Partner / reseller agreement live** — sub-account API access | Multi-tenancy is designed correctly from Phase 1; Phase 0 is not "sign up + KYC" |

## 3. Decomposition strategy

**Capability-first → track-parallel.**

- **Phases 0 through 7** are end-to-end capability slices. Each phase delivers a user-visible capability through every layer of the stack (telephony → runtime → orchestration → UI → ops). Slow per slice, but every slice is shippable, learnable, and revenue-eligible.
- **After the switch trigger fires** (see §6), the team transitions to **4 permanent parallel tracks** that run forever. Tracks coordinate via versioned contracts and weekly integration check-ins.

This hybrid was chosen over alternatives (pure capability-first, pure track-parallel from day 1, layer-first bottom-up) because it gives discipline early when the architecture is still hardening and unlocks the funded team's throughput once the spine is battle-tested.

## 4. Capability-first phases (Phase 0 → 7)

### Phase 0 — Foundation Slice
**Goal:** prove the whole stack works end-to-end before anything else gets built on it.

**Definition of done:** one outbound call originating from the backend dials a real Vobiz number, is answered by a managed agent runtime (Vapi or Retell) running a hardcoded prompt, the transcript and recording land in the database, and a minimal internal dashboard shows the call.

**Sub-deliverables:**
- Monorepo + backend skeleton (FastAPI)
- Single-tenant Postgres
- `TelephonyAdapter` abstraction (Vobiz is implementation #1; designed for swap)
- `AgentRuntimeAdapter` abstraction (Vapi or Retell is implementation #1)
- Vobiz webhook receiver + VobizXML response builder
- Observability baseline: structured logs, traces, error tracking
- Minimal admin UI to view calls

**Explicitly NOT in Phase 0:** auth, multi-tenant, agent builder, RAG, anything else.

**Why first:** validates every architectural assumption. If Vobiz webhook latency, runtime barge-in behavior, or the recording pipeline doesn't work like assumed, it surfaces here — not in Phase 4.

### Phase 1 — Multi-tenant + sub-account provisioning slice
**Goal:** many customers, each isolated, each with their own Vobiz sub-account and numbers — leveraging partner status.

**Definition of done:** Phase 0's hardcoded agent now runs as a specific tenant's agent on that tenant's dedicated Vobiz number, with strict data isolation between tenants.

**Sub-deliverables:**
- Auth (Clerk or Supabase Auth — final pick in design spec)
- Org / user data model
- `VobizPartnerProvisioner` — creates sub-account on org creation, buys number on demand, attaches to a Vobiz application
- Tenant-scoped data model with RLS
- Per-tenant API keys
- Tenant dashboard skeleton
- Secrets isolation per tenant

**Why now:** partner status makes this cheap to do now and brutally expensive to retrofit. Every later slice assumes multi-tenancy exists.

**Hard gate:** no Phase 2 work begins until Phase 0 and Phase 1 are both deployed to a real environment and verified with real Vobiz calls. The spine must be production-grade.

### Phase 2 — No-code Agent Builder slice
**Goal:** a customer admin (non-developer) can create, configure, test, and ship their own outbound agent without touching code or contacting Voxora.

**Sub-deliverables:**
- Agent CRUD UI with outbound-sales-tailored fields: persona, first-line opener, value pitch, discovery questions, objection-handling library, disqualification rules, call-end conditions, voice selection (TTS provider + voice ID), language (English / Hinglish / Hindi as selectable personas — full Hindi voice models defer to Track C)
- Agent versioning (every save = a version, live agent points at one version, one-click rollback)
- Knowledge base + RAG: PDF / URL / pasted-doc ingest, chunked and embedded into pgvector, retrieved at runtime as agent context
- Test-call playground: admin enters their own phone number, agent calls them immediately with the current draft (single most important UX for builder confidence)
- Guardrails config: banned topics, mandatory disclosures, escalation triggers

**Explicit YAGNI cuts:** no multi-agent / sub-agent orchestration, no visual flow-graph builder (prompt + structured fields beats Dialogflow-style graphs for LLM agents), no templates marketplace.

### Phase 3 — Outbound Campaign + Dialer slice
**Goal:** this is the actual outbound product. Upload leads, launch a campaign, watch it run.

**Sub-deliverables:**
- Lead list ingest: CSV upload + field mapping; lead schema (phone, name, custom fields piped into agent context)
- Campaign config: assigned agent + version, call-window hours (default 09:00–21:00 IST), max attempts per lead, retry interval, daily/hourly call cap, caller-ID / DID rotation pool
- Dialer engine: preview-style dialer for v1 (one call at a time per worker, scales by worker count); predictive dialing deferred to Track B future work
- Per-tenant opt-out list (internal DNC) **hook** and basic store: every lead is checked against the tenant's own opt-out list before dialing, and any in-call "remove me" detection appends to it. **This is the per-tenant opt-out only — regulator NCPR / operator DND scrubbing is Phase 4.**
- Real-time campaign monitor: live counts of dialing / connected / completed / failed, list of in-flight calls, drill-down to live transcript
- Lead disposition: structured outcome per call (qualified / not-interested / callback / DNC-request / no-answer / etc.) extracted by the agent at call end

**Pilot milestone:** Phase 3 is the first phase where a **closed pilot with a friendly customer** should begin. Do not wait for Phase 4–7 polish.

### Phase 4 — Compliance Engine slice (India-grade)
**Goal:** make the platform safe and defensible to operate outbound at scale. **Single biggest moat** versus generic global voice-AI platforms.

**Sub-deliverables:**
- DND scrubbing service: every lead checked against NCPR + operator DND before dialing; results cached with TTL; scrub-evidence logged per call
- Time-window enforcement: hard block on calls outside 09:00–21:00 IST per TRAI; per-tenant override only with documented justification
- Consent + disclosure engine: mandatory opening-disclosure script enforcement (verified by post-call transcript check), recording-disclosure language, opt-out detection ("put me on DND") with automatic DNC-list addition
- Immutable audit log: append-only event log per call (dial attempt, DND check result, consent disclosure said, opt-out captured, recording stored) suitable for regulator response
- Per-tenant compliance dashboard + exportable reports: call volume by hour-of-day, DND scrub stats, opt-out rates, consent-disclosure compliance rate
- Auto-pause triggers: if a tenant's opt-out rate spikes or disclosure-compliance drops, auto-pause their campaigns and alert

### Phase 5 — Tools & Integrations slice
**Goal:** agents do real work — book meetings, push leads to CRMs, hand off to humans.

**Sub-deliverables:**
- Tool registry: formal abstraction for function-calling tools, per-agent enable/disable, per-tool config
- Calendar tools: Cal.com + Google Calendar (book / reschedule / cancel from inside a call)
- CRM connectors (in order): LeadSquared (most India-specific), Zoho, HubSpot, Salesforce. Two-way sync: pull leads, push dispositions and recordings
- Live transfer to human: warm transfer via Vobiz to a configured human agent's phone / SIP when escalation triggers fire
- Outbound webhooks: every call event POSTable to a tenant-configured URL (the "Zapier escape hatch")
- WhatsApp follow-up tool: after a successful call, send the lead a WhatsApp message via a configured WABA number (high-leverage in India, low build cost given a WABA provider)

### Phase 6 — Analytics & QA slice
**Goal:** customers see what is working and improve. Drives retention.

**Sub-deliverables:**
- Call-level metrics: connect rate, conversation duration, talk/listen ratio, sentiment trajectory, objection categories, qualification rate per agent
- Agent eval suite: define evaluation rubrics; run them offline against a sample of historical calls; track agent quality across versions. **This is the deepest moat from Voxora's Dialogflow CX / agent-evaluation experience — most competitors have nothing here.**
- Automated QA scorecards: every call auto-scored against a tenant-defined rubric (e.g. "did the agent disclose recording? did they ask the discovery questions? did they handle the price objection?")
- Cost-per-conversation: minute cost + LLM cost + TTS cost + transcription cost + tool-call cost, rolled up per call, per campaign, per agent
- A/B testing: split traffic between two agent versions; measure outcome differences

### Phase 7 — Billing & Self-serve slice
**Goal:** a stranger can sign up, fund a wallet, launch a campaign without ever talking to Voxora's sales team.

**Sub-deliverables:**
- Pricing tiers + plan limits (numbers, concurrent calls, monthly minutes, seats)
- Usage metering per tenant: minutes, LLM tokens, TTS characters, transcription seconds, tool calls
- Razorpay + Stripe integration (India + international)
- Wallet / prepaid model with top-up + auto-recharge; suspend on empty wallet
- Invoices, GST handling, plan-change flows
- Self-serve onboarding: KYC, agreement acceptance, first number provisioning, sample agent template — flowable in under 10 minutes

### Parallelisation note for Phases 4–7
Phases 4–7 collapse into roughly two parallel pairs once the team is comfortable, even before the formal "switch":
- Phase 4 (compliance) and Phase 5 (tools) are independent and can run in parallel
- Phase 6 (analytics) and Phase 7 (billing) are independent and can run in parallel

The "phases as numbers" framing is for clarity; execution order may overlap.

## 5. Dependency graph (summary)

```
Phase 0  (spine)
   |
Phase 1  (multi-tenant)        ← hard gate: no Phase 2 work until 0 & 1 are in prod
   |
Phase 2  (agent builder)
   |
Phase 3  (campaigns / dialer)  ← closed pilot starts here
   |
   +--- Phase 4 (compliance) ----+
   +--- Phase 5 (tools / CRM) ---+
                                 |
   +--- Phase 6 (analytics) -----+
   +--- Phase 7 (billing) -------+
                                 |
                          [SWITCH TRIGGER]
                                 |
                +----------------+----------------+
                |                |                |                |
            Track A          Track B          Track C          Track D
          Platform/Infra   Voice Runtime    Agent Studio    Compliance/
                           & Telephony                       Analytics/
                           (A → B migration                  Growth
                            lives here)
```

## 6. The Switch Trigger (capability-first → track-parallel)

The team transitions from sequential capability slices to 4 permanent parallel tracks **when all of these are true**:

1. Phase 7 (self-serve billing) is shipped.
2. At least 3 paying customers are running real campaigns in production (not pilots).
3. On-call rotation exists and SEV-1s have a documented runbook.
4. The `TelephonyAdapter` and `AgentRuntimeAdapter` abstractions have been touched by at least one swap or upgrade (proving they are real abstractions, not aspirational ones).

The trigger is not "we finished Phase 7." It is "the spine is real."

Switching before the spine is battle-tested means each track will build on assumptions the others can't see, leading to integration hell.

## 7. The 4 parallel tracks (post-switch)

### Track A — Platform & Infra
Auth, multi-tenant data model, billing evolution, deploys, SRE, observability, security / SOC2, data residency, performance, cost control. The boring-but-critical track that everything else sits on.

### Track B — Voice Runtime & Telephony
Path A → B migration (see §8). Plus: barge-in / interruption tuning, latency optimisation, codec / quality work, regional PoPs, dialer evolution (predictive, blended), call quality monitoring (MOS, packet loss).

### Track C — Agent Studio
Builder UI evolution, RAG quality, tool ecosystem expansion, multi-agent orchestration (when needed), agent eval / QA depth, templates marketplace, regional language support (Hindi, Gujarati, Tamil voices + Hinglish handling), prompt-engineering automation, voice cloning.

### Track D — Compliance, Analytics, Growth
Deeper compliance (state-specific rules, international when expanding), advanced analytics + industry benchmarks, white-label + reseller console, partner program tooling, marketplace, GTM-enabling features (referral, affiliate, public agent gallery).

Tracks coordinate via versioned API contracts and weekly integration check-ins. No track depends on another in lockstep.

## 8. Path A → B Migration (lives in Track B)

The migration is gradual and per-critical-path, not a big-bang rewrite. Order:

1. **Telephony-side first.** Already owned — Vobiz is the telephony layer. Nothing to migrate.
2. **Streaming spike.** Get a single end-to-end call working on Vobiz `<Stream>` (WebSocket bidirectional audio) + Pipecat or LiveKit Agents + your own STT/LLM/TTS pipeline, in parallel with the managed runtime. Run it as an A/B for one tenant, measure latency, quality, cost.
3. **Migrate inbound calls first.** Lower stakes, fewer compliance edge cases.
4. **Migrate outbound calls.** Only once inbound has been stable in prod for 60+ days.
5. **Retire managed runtime adapter** once less than 5% of traffic is on it — but keep the adapter in code as a fallback for at least 6 more months.

The whole migration is a Track B campaign running for 3–6 months after the switch. It is not a single phase; it is a sustained programme.

## 9. Cross-cutting concerns (threaded through every phase)

These do not get a phase number because shoving them into a single phase is the wrong move — they live in every phase.

- **Security & secrets management.** Every phase adds new secrets (Vobiz, LLM, TTS, CRMs, Razorpay). KMS-backed, per-tenant isolation, rotation policy — established in Phase 0.
- **Observability.** Structured logs, traces, metrics, error tracking. Phase 0 sets the baseline; every later phase adds spans and dashboards for the new surface.
- **Deployment & IaC.** Terraform or Pulumi from Phase 0. No phase is "done" without prod deploy automation.
- **Design system.** Shared UI components from the first dashboard onward. Phase 2 (builder) is the natural place to formalise it.
- **Data model versioning & migrations.** Every phase ships its migrations cleanly. No manual SQL in production.
- **Documentation.** Every phase produces user docs (customer-facing) and internal architecture docs (for the next phase's author).

## 10. Explicit YAGNI list (out of scope for v1)

To prevent scope creep, these are explicitly deferred to the named post-switch track. They are not in the Phase 0–7 roadmap.

- Voice + chat omnichannel (chat agent platform) — Track C future
- Native WhatsApp agent (vs WhatsApp follow-up *tool* in Phase 5) — Track C future
- Regional languages beyond English / Hinglish — Track C future
- Predictive dialer (vs preview dialer in Phase 3) — Track B future
- Templates marketplace — Track C future
- Public white-label / reseller console UI (vs technical multi-tenant support which exists from Phase 1) — Track D future
- Multi-agent / sub-agent orchestration — Track C future
- International expansion / non-India compliance — Track D future
- Voice cloning / custom voice training — Track C future
- SOC 2 / ISO 27001 certification — Track A, triggered by first enterprise deal demand
- Mobile apps — Track C, not before second-year planning

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Managed runtime (Vapi / Retell) latency or quality blocks Phase 0 sign-off | Phase 0 includes a real call test. If managed runtime fails the bar, fall back to a streaming-runtime spike inside Phase 0 itself. |
| Vobiz partner API gaps appear during Phase 1 multi-tenant provisioning | Identify gaps in a Phase 1 design spike before committing to full Phase 1 build. Escalate to Vobiz partner support early. |
| First paying customer pushes for a feature on the YAGNI list | The YAGNI list exists exactly for this pressure. Negotiate scope; promote items to roadmap only via explicit roadmap update. |
| Track parallelisation begins before the spine is real | The switch trigger criteria in §6 are non-negotiable gates, not aspirations. Hold the line. |
| Compliance gap discovered in production after Phase 3 pilot | Phase 4 (compliance) cannot be skipped to chase Phase 5/6. Pilot customers are warned in writing that compliance is closing-in-progress. |
| Path A → B migration disrupts a paying customer | Migration is per-tenant and A/B, never a forced cutover. Inbound first because the stakes are lower. |

## 12. Next steps after this roadmap is approved

1. Pick **Phase 0** as the next sub-project to design in detail.
2. Open a new brainstorming session **scoped to Phase 0 only** to produce a design spec at `docs/superpowers/specs/<date>-phase-0-foundation-slice-design.md`.
3. Use the writing-plans skill to produce an implementation plan from that spec.
4. Execute the plan.
5. Return to this roadmap when Phase 0 ships, to pick Phase 1.

This roadmap is a living document. Update it whenever a constraint in §2 changes, whenever a phase finishes, and whenever an item moves between the active roadmap and the YAGNI list in §10.
