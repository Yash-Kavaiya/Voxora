"use client";
import * as React from "react";

// Phase 0: no auth — internal-only ingress via Cloudflare WAF allowlist.
// Phase 1: swap this single component to wrap children in Clerk / Supabase Auth.
// Keep the import path stable so the rest of the app does not change.
export function AuthBoundary({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
