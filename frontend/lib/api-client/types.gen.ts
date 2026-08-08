// GENERATED-LIKE STUB — replace with output of `pnpm openapi:generate` once Plan B Task 23 commits backend/openapi.json. Schema kept in sync manually until then; OpenAPI-diff CI gate will catch drift.

export type CallResponse = {
  id: string;
  to_number: string;
  from_number: string;
  runtime_provider: string;
  status: string;
  vobiz_call_sid: string | null;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number | null;
  cost_estimate_cents: number | null;
  hardcoded_prompt_version: string;
};

export type Turn = {
  speaker: "agent" | "user";
  text: string;
  started_at_ms: number;
};

export type CallDetailResponse = {
  call: CallResponse;
  turns: Turn[];
  recording: {
    id: string;
    duration_seconds: number | null;
  } | null;
};

export type CreateCallBody = {
  to_number: string;
  runtime_provider: string;
  hardcoded_prompt_version: string;
};

export type ListCallsQuery = {
  limit?: number;
  offset?: number;
  runtime?: string;
  status_filter?: string;
};

export type SpikeSummaryRow = {
  runtime_provider: string;
  n: number;
  avg_ttft: number | null;
  avg_mos: number | null;
  avg_cost: number | null;
};

export type SpikeDecisionResponse = {
  chosen: string | null;
  link: string;
};
