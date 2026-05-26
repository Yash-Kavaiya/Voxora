import { client } from "./api-client/sdk.gen";

const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

client.setConfig({
  baseUrl,
  // Phase 1: inject Authorization header here from the AuthBoundary context
});

export * as api from "./api-client/sdk.gen";
export type * from "./api-client/types.gen";
