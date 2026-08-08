// GENERATED-LIKE STUB — replace with output of `pnpm openapi:generate` once Plan B Task 23 commits backend/openapi.json. Schema kept in sync manually until then; OpenAPI-diff CI gate will catch drift.

import type {
  CallDetailResponse,
  CallResponse,
  CreateCallBody,
  ListCallsQuery,
  SpikeSummaryRow,
  SpikeDecisionResponse,
} from "./types.gen";

let _baseUrl = "http://localhost:8000";

export const client = {
  setConfig(opts: { baseUrl: string }): void {
    _baseUrl = opts.baseUrl;
  },
};

export type Result<T> = {
  data: T | undefined;
  error: unknown | undefined;
};

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<Result<T>> {
  try {
    const headers: Record<string, string> | undefined = body
      ? { "content-type": "application/json" }
      : undefined;
    const init: RequestInit = {
      method,
      cache: "no-store",
    };
    if (headers) init.headers = headers;
    if (body !== undefined) init.body = JSON.stringify(body);

    const r = await fetch(`${_baseUrl}${path}`, init);
    if (!r.ok) {
      return {
        data: undefined,
        error: { status: r.status, body: await r.text() },
      };
    }
    const data = (await r.json()) as T;
    return { data, error: undefined };
  } catch (e) {
    return { data: undefined, error: e };
  }
}

export async function createCall(opts: {
  body: CreateCallBody;
}): Promise<Result<CallResponse>> {
  return request<CallResponse>("POST", "/api/calls", opts.body);
}

export async function listCalls(opts: {
  query?: ListCallsQuery;
} = {}): Promise<Result<CallResponse[]>> {
  const q = opts.query ?? {};
  const params = new URLSearchParams();
  if (q.limit !== undefined) params.set("limit", String(q.limit));
  if (q.offset !== undefined) params.set("offset", String(q.offset));
  if (q.runtime !== undefined) params.set("runtime", q.runtime);
  if (q.status_filter !== undefined) params.set("status_filter", q.status_filter);
  const qs = params.toString();
  const path = qs ? `/api/calls?${qs}` : "/api/calls";
  return request<CallResponse[]>("GET", path);
}

export async function getCall(opts: {
  path: { call_id: string };
}): Promise<Result<CallDetailResponse>> {
  const callId = encodeURIComponent(opts.path.call_id);
  return request<CallDetailResponse>("GET", `/api/calls/${callId}`);
}

export async function spikeSummary(): Promise<Result<SpikeSummaryRow[]>> {
  return request<SpikeSummaryRow[]>("GET", "/api/spike/summary");
}

export async function spikeDecision(): Promise<Result<SpikeDecisionResponse>> {
  return request<SpikeDecisionResponse>("GET", "/api/spike/decision");
}
