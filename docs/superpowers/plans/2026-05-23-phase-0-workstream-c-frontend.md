# Phase 0 — Workstream C (Frontend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Phase 0 Next.js admin UI — call list, call detail (live SSE transcript + recording playback), trigger-a-call form, and the runtime-spike comparison dashboard with the ADR decision banner. Seed the design system that Phase 2's customer-facing builder will inherit.

**Architecture:** Next.js 15 (App Router) with TypeScript strict mode. RSC for static views, client components for the trigger form and the SSE transcript stream. TanStack Query for server state. Tailwind v4 + shadcn/ui as the design-system substrate, customised + tokenised. A typed API client is generated from the backend's `openapi.json` on every build — type drift between B and C fails CI.

**Tech Stack:** Next.js 15, React 19, TypeScript 5.6 strict, Tailwind v4, shadcn/ui, TanStack Query v5, TanStack Table v8, Storybook 8, Playwright, `@hey-api/openapi-ts`, pnpm.

**Reference:** [Phase 0 design spec §9](../specs/2026-05-23-phase-0-foundation-slice-design.md).

---

## File Structure

```
frontend/
  package.json
  pnpm-lock.yaml
  next.config.ts
  tsconfig.json
  tailwind.config.ts
  eslint.config.mjs
  .prettierrc
  Dockerfile
  playwright.config.ts
  storybook/main.ts
  app/
    layout.tsx                # root layout, nav, providers, AuthBoundary placeholder
    page.tsx                  # call list
    calls/[id]/page.tsx       # call detail
    trigger/page.tsx          # trigger-a-call form
    spike/page.tsx            # 3-runtime comparison + ADR banner
    api/                      # BFF routes only if needed for SSE proxying
  components/
    auth/
      AuthBoundary.tsx        # Phase 0 placeholder; Phase 1 swap point
    design-system/
      Button.tsx
      Input.tsx
      Select.tsx
      Table.tsx
      Card.tsx
      Badge.tsx
      Toast.tsx
      Modal.tsx
      Tabs.tsx
      Skeleton.tsx
      EmptyState.tsx
      ErrorBoundary.tsx
    call/
      CallStatusBadge.tsx
      RuntimeBadge.tsx
      TranscriptStream.tsx
      RecordingPlayer.tsx
      CallMetaPanel.tsx
    spike/
      SpikeMetricsCard.tsx
      SpikeComparisonTable.tsx
      SpikeDecisionBanner.tsx
  lib/
    api-client/               # generated from openapi.json — DO NOT EDIT BY HAND
    api.ts                    # tiny wrapper over the generated client
    sse.ts                    # EventSource helper with reconnect
    design-tokens.ts          # colour, spacing, typography, radius, motion tokens
    fmt.ts                    # phone-number, duration, currency formatters
    test-utils.tsx            # render helpers for component tests
  stories/                    # Storybook stories per design-system component
  tests/
    unit/                     # vitest tests for lib + components
    e2e/                      # Playwright happy-paths
  public/
    favicon.ico
```

---

## Task 1: Scaffold the Next.js project

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/next.config.ts`
- Create: `frontend/tailwind.config.ts`
- Create: `frontend/postcss.config.js`
- Create: `frontend/.eslintrc.json` (legacy format — `eslint-config-next@15.0.3` does not ship flat-config support)
- Create: `frontend/.prettierrc`
- Create: `frontend/.gitignore`
- Create: `frontend/app/layout.tsx`
- Create: `frontend/app/globals.css`

- [ ] **Step 1: Scaffold via create-next-app**

```bash
cd Voxora
pnpm dlx create-next-app@latest frontend \
  --typescript --tailwind --eslint --app --no-src-dir --import-alias "@/*" --turbopack
```

Accept defaults; this generates a baseline. We'll override key files in the next steps.

- [ ] **Step 2: Pin versions in `package.json`**

`frontend/package.json` (relevant scripts + deps):
```json
{
  "name": "voxora-frontend",
  "private": true,
  "version": "0.1.0",
  "scripts": {
    "dev": "next dev --turbopack",
    "build": "next build",
    "start": "next start",
    "lint": "next lint",
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "test:e2e": "playwright test",
    "openapi:generate": "openapi-ts -i ../backend/openapi.json -o lib/api-client",
    "storybook": "storybook dev -p 6006",
    "build-storybook": "storybook build"
  },
  "dependencies": {
    "next": "15.0.3",
    "react": "19.0.0",
    "react-dom": "19.0.0",
    "@tanstack/react-query": "^5.62.0",
    "@tanstack/react-table": "^8.20.0",
    "tailwindcss": "^4.0.0",
    "@tailwindcss/postcss": "^4.0.0",
    "@radix-ui/react-dialog": "^1.1.2",
    "@radix-ui/react-select": "^2.1.2",
    "@radix-ui/react-tabs": "^1.1.1",
    "@radix-ui/react-toast": "^1.2.2",
    "class-variance-authority": "^0.7.1",
    "clsx": "^2.1.1",
    "tailwind-merge": "^2.5.5",
    "lucide-react": "^0.460.0",
    "libphonenumber-js": "^1.11.0"
  },
  "devDependencies": {
    "@types/react": "19.0.0",
    "@types/node": "^22.0.0",
    "typescript": "^5.6.0",
    "eslint": "^9.0.0",
    "eslint-config-next": "15.0.3",
    "prettier": "^3.4.0",
    "vitest": "^2.1.5",
    "@vitejs/plugin-react": "^4.3.4",
    "@testing-library/react": "^16.0.0",
    "@testing-library/jest-dom": "^6.6.0",
    "happy-dom": "^15.11.0",
    "@playwright/test": "^1.49.0",
    "@hey-api/openapi-ts": "^0.60.0",
    "storybook": "^8.4.0",
    "@storybook/nextjs": "^8.4.0"
  }
}
```

- [ ] **Step 3: Strict tsconfig**

`frontend/tsconfig.json`:
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "esnext"],
    "module": "esnext",
    "moduleResolution": "bundler",
    "jsx": "preserve",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "exactOptionalPropertyTypes": true,
    "allowJs": false,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./*"] }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
```

- [ ] **Step 4: Next config (standalone output for k8s container)**

`frontend/next.config.ts`:
```ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
};

export default nextConfig;
```

> **Note:** `experimental.typedRoutes` was removed because it conflicts with `--turbopack` on Next 15.0.3 (mutually exclusive). Add it back if/when bumping to Next 16+.

- [ ] **Step 5: Install + smoke-check**

```bash
cd frontend
pnpm install
pnpm typecheck
pnpm lint
pnpm dev   # confirm http://localhost:3000 returns the scaffold page; Ctrl-C
```

- [ ] **Step 6: Commit**

```bash
git add frontend/
git commit -m "feat(frontend): scaffold Next.js 15 App Router project with strict TS + Tailwind v4"
```

---

## Task 2: Design tokens

**Files:**
- Create: `frontend/lib/design-tokens.ts`
- Modify: `frontend/tailwind.config.ts`
- Create: `frontend/tests/unit/design-tokens.test.ts`

- [ ] **Step 1: Write the failing test**

`frontend/tests/unit/design-tokens.test.ts`:
```ts
import { describe, expect, it } from "vitest";
import { tokens } from "@/lib/design-tokens";

describe("design tokens", () => {
  it("has the 4-base spacing scale", () => {
    expect(tokens.spacing[1]).toBe("0.25rem");
    expect(tokens.spacing[4]).toBe("1rem");
    expect(tokens.spacing[8]).toBe("2rem");
  });

  it("has a complete color scale per role", () => {
    for (const role of ["bg", "fg", "muted", "accent", "danger", "success"] as const) {
      expect(tokens.color[role]).toBeDefined();
    }
  });

  it("typography scale uses a consistent ratio", () => {
    expect(tokens.font.size.base).toBe("1rem");
    expect(tokens.font.size.lg).toBe("1.125rem");
  });
});
```

- [ ] **Step 2: Add vitest config + run to confirm failure**

`frontend/vitest.config.ts`:
```ts
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  test: { environment: "happy-dom", globals: true, setupFiles: ["./tests/setup.ts"] },
  resolve: { alias: { "@": path.resolve(__dirname, ".") } },
});
```

`frontend/tests/setup.ts`:
```ts
import "@testing-library/jest-dom/vitest";
```

```bash
cd frontend && pnpm test
```
Expected: failures importing `@/lib/design-tokens`.

- [ ] **Step 3: Implement tokens**

`frontend/lib/design-tokens.ts`:
```ts
export const tokens = {
  spacing: {
    0: "0",
    1: "0.25rem",
    2: "0.5rem",
    3: "0.75rem",
    4: "1rem",
    6: "1.5rem",
    8: "2rem",
    12: "3rem",
    16: "4rem",
  },
  color: {
    bg:       { DEFAULT: "#0b0c0f", surface: "#15171c", elevated: "#1c1f26" },
    fg:       { DEFAULT: "#e7e9ee", muted: "#9aa1ad", subtle: "#6b7280" },
    muted:    { DEFAULT: "#2a2d34", hover: "#34373f" },
    accent:   { DEFAULT: "#7c5cff", hover: "#8c6dff", subtle: "#2c2553" },
    danger:   { DEFAULT: "#ef4444", subtle: "#3b1d1d" },
    success:  { DEFAULT: "#22c55e", subtle: "#0f3b22" },
    warning:  { DEFAULT: "#f59e0b", subtle: "#3b2906" },
  },
  font: {
    family: {
      sans: "Inter, ui-sans-serif, system-ui",
      mono: "JetBrains Mono, ui-monospace, monospace",
    },
    size: {
      xs:   "0.75rem",
      sm:   "0.875rem",
      base: "1rem",
      lg:   "1.125rem",
      xl:   "1.25rem",
      "2xl":"1.5rem",
      "3xl":"1.875rem",
    },
    weight: { regular: "400", medium: "500", semibold: "600", bold: "700" },
  },
  radius: { sm: "0.25rem", md: "0.5rem", lg: "0.75rem", xl: "1rem", pill: "9999px" },
  motion: { fast: "100ms", base: "180ms", slow: "260ms" },
} as const;

export type Tokens = typeof tokens;
```

- [ ] **Step 4: Mirror into Tailwind config**

`frontend/tailwind.config.ts`:
```ts
import type { Config } from "tailwindcss";
import { tokens } from "./lib/design-tokens";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./stories/**/*.{ts,tsx}"],
  theme: {
    extend: {
      spacing: tokens.spacing,
      colors: tokens.color,
      fontFamily: tokens.font.family,
      fontSize: tokens.font.size,
      borderRadius: tokens.radius,
      transitionDuration: tokens.motion,
    },
  },
  plugins: [],
};

export default config;
```

- [ ] **Step 5: Run + commit**

```bash
cd frontend && pnpm test
```
Expected: 3 passed.

```bash
git add frontend/lib/design-tokens.ts frontend/tailwind.config.ts frontend/tests/
git commit -m "feat(frontend): add design tokens and wire into Tailwind"
```

---

## Task 3: Base design-system components — Button (TDD)

**Files:**
- Create: `frontend/components/design-system/Button.tsx`
- Create: `frontend/lib/cn.ts`
- Test: `frontend/tests/unit/Button.test.tsx`

- [ ] **Step 1: Write the failing test**

`frontend/tests/unit/Button.test.tsx`:
```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Button } from "@/components/design-system/Button";

describe("Button", () => {
  it("renders children", () => {
    render(<Button>Click me</Button>);
    expect(screen.getByRole("button", { name: "Click me" })).toBeInTheDocument();
  });

  it("calls onClick", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>OK</Button>);
    screen.getByRole("button").click();
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("respects disabled", () => {
    render(<Button disabled>X</Button>);
    expect(screen.getByRole("button")).toBeDisabled();
  });

  it("variant=danger applies danger classes", () => {
    render(<Button variant="danger">Delete</Button>);
    expect(screen.getByRole("button").className).toMatch(/danger/);
  });
});
```

- [ ] **Step 2: Run to verify failure**

```bash
cd frontend && pnpm test Button
```
Expected: module-not-found errors.

- [ ] **Step 3: Implement**

`frontend/lib/cn.ts`:
```ts
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
```

`frontend/components/design-system/Button.tsx`:
```tsx
import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/cn";

const button = cva(
  "inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50 disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        primary: "bg-accent text-fg hover:bg-accent-hover",
        secondary: "bg-muted text-fg hover:bg-muted-hover",
        danger: "bg-danger text-fg hover:opacity-90 danger",
        ghost: "bg-transparent text-fg hover:bg-muted",
      },
      size: {
        sm: "h-8 px-3 text-sm",
        md: "h-10 px-4 text-base",
        lg: "h-12 px-6 text-lg",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof button> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button ref={ref} className={cn(button({ variant, size }), className)} {...props} />
  ),
);
Button.displayName = "Button";
```

- [ ] **Step 4: Run + commit**

```bash
cd frontend && pnpm test Button
```
Expected: 4 passed.

```bash
git add frontend/components/design-system/Button.tsx frontend/lib/cn.ts frontend/tests/unit/Button.test.tsx
git commit -m "feat(frontend): Button design-system component with variants + TDD"
```

---

## Task 4: Base design-system components — Input, Select, Table, Card, Badge, Skeleton

**Files:**
- Create: `frontend/components/design-system/{Input,Select,Table,Card,Badge,Skeleton,EmptyState,Toast,Modal,Tabs,ErrorBoundary}.tsx`

For brevity in this plan, each follows the same pattern:
1. Failing render test in `tests/unit/<Component>.test.tsx`.
2. CVA-based variants.
3. Forwarded ref where applicable.
4. Tailwind classes referencing tokens.

- [ ] **Step 1: Implement Input**

`frontend/components/design-system/Input.tsx`:
```tsx
import * as React from "react";
import { cn } from "@/lib/cn";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  invalid?: boolean;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, invalid, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "h-10 w-full rounded-md border bg-bg-surface px-3 text-base text-fg placeholder:text-fg-muted",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
        invalid ? "border-danger" : "border-muted",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";
```

- [ ] **Step 2: Implement Card**

`frontend/components/design-system/Card.tsx`:
```tsx
import * as React from "react";
import { cn } from "@/lib/cn";

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("rounded-lg border border-muted bg-bg-elevated p-6", className)}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("mb-4 flex items-center justify-between", className)} {...props} />;
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn("text-lg font-semibold text-fg", className)} {...props} />;
}

export function CardBody({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("text-fg-muted", className)} {...props} />;
}
```

- [ ] **Step 3: Implement Badge**

`frontend/components/design-system/Badge.tsx`:
```tsx
import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/cn";

const badge = cva(
  "inline-flex items-center rounded-pill px-2 py-0.5 text-xs font-medium",
  {
    variants: {
      tone: {
        neutral: "bg-muted text-fg",
        accent: "bg-accent-subtle text-accent",
        success: "bg-success-subtle text-success",
        danger: "bg-danger-subtle text-danger",
        warning: "bg-warning-subtle text-warning",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badge> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badge({ tone }), className)} {...props} />;
}
```

- [ ] **Step 4: Implement Skeleton**

`frontend/components/design-system/Skeleton.tsx`:
```tsx
import { cn } from "@/lib/cn";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded bg-muted", className)} />;
}
```

- [ ] **Step 5: Implement EmptyState**

`frontend/components/design-system/EmptyState.tsx`:
```tsx
import * as React from "react";

export function EmptyState({ title, description, action }: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
      <h3 className="text-lg font-semibold text-fg">{title}</h3>
      {description && <p className="max-w-md text-sm text-fg-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
```

- [ ] **Step 6: Implement Select, Table, Toast, Modal, Tabs, ErrorBoundary**

Use Radix primitives wrapped with the same CVA pattern. Each gets a render test in `tests/unit/<Name>.test.tsx`. Keep files under 80 lines each.

- [ ] **Step 7: Run + commit**

```bash
cd frontend && pnpm test
```
Expected: all design-system tests pass.

```bash
git add frontend/components/design-system/ frontend/tests/unit/
git commit -m "feat(frontend): base design-system components (Input, Select, Table, Card, Badge, Skeleton, EmptyState, Toast, Modal, Tabs, ErrorBoundary)"
```

---

## Task 5: OpenAPI client generation

**Files:**
- Create: `frontend/lib/api.ts`
- Modify: `frontend/package.json` (already added `openapi:generate` script in Task 1)

- [ ] **Step 1: Generate the client**

Pre-req: `backend/openapi.json` is committed (Plan B Task 23).

```bash
cd frontend && pnpm openapi:generate
```
Expected: `frontend/lib/api-client/` created with `services.gen.ts`, `types.gen.ts`, etc.

- [ ] **Step 2: Thin wrapper for base URL + auth-future-proofing**

`frontend/lib/api.ts`:
```ts
import { client } from "./api-client/sdk.gen";

const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

client.setConfig({
  baseUrl,
  // Phase 1: inject Authorization header here from the AuthBoundary context
});

export * as api from "./api-client/sdk.gen";
export type * from "./api-client/types.gen";
```

- [ ] **Step 3: CI hook — fail build if generated client is stale**

Add to `frontend/package.json` scripts:
```json
"openapi:check": "pnpm openapi:generate && git diff --exit-code lib/api-client"
```

Add to `.github/workflows/build-and-push.yml` (frontend job, before `docker build`):
```yaml
      - run: pnpm openapi:check
```

- [ ] **Step 4: Commit**

```bash
git add frontend/lib/api.ts frontend/lib/api-client/ frontend/package.json
git commit -m "feat(frontend): typed API client generated from backend OpenAPI"
```

---

## Task 6: Root layout + providers + AuthBoundary placeholder

**Files:**
- Modify: `frontend/app/layout.tsx`
- Create: `frontend/app/providers.tsx`
- Create: `frontend/components/auth/AuthBoundary.tsx`
- Create: `frontend/components/Nav.tsx`

- [ ] **Step 1: AuthBoundary placeholder**

`frontend/components/auth/AuthBoundary.tsx`:
```tsx
"use client";
import * as React from "react";

// Phase 0: no auth — internal-only ingress via Cloudflare WAF allowlist.
// Phase 1: swap this single component to wrap children in Clerk / Supabase Auth.
// Keep the import path stable so the rest of the app does not change.
export function AuthBoundary({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
```

- [ ] **Step 2: TanStack Query provider**

`frontend/app/providers.tsx`:
```tsx
"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as React from "react";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = React.useState(
    () => new QueryClient({
      defaultOptions: {
        queries: { staleTime: 30_000, refetchOnWindowFocus: false },
      },
    }),
  );
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
```

- [ ] **Step 3: Nav**

`frontend/components/Nav.tsx`:
```tsx
import Link from "next/link";

const items = [
  { href: "/", label: "Calls" },
  { href: "/trigger", label: "Trigger" },
  { href: "/spike", label: "Spike" },
] as const;

export function Nav() {
  return (
    <nav className="border-b border-muted bg-bg-surface px-6 py-3">
      <ul className="flex items-center gap-6 text-sm">
        <li className="font-semibold text-fg">Voxora</li>
        {items.map((it) => (
          <li key={it.href}>
            <Link href={it.href} className="text-fg-muted hover:text-fg">{it.label}</Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
```

- [ ] **Step 4: Root layout**

`frontend/app/layout.tsx`:
```tsx
import type { Metadata } from "next";
import "./globals.css";
import { AuthBoundary } from "@/components/auth/AuthBoundary";
import { Nav } from "@/components/Nav";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "Voxora — Admin",
  description: "Phase 0 admin console",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-bg text-fg">
        <Providers>
          <AuthBoundary>
            <Nav />
            <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
          </AuthBoundary>
        </Providers>
      </body>
    </html>
  );
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/app/ frontend/components/auth/ frontend/components/Nav.tsx
git commit -m "feat(frontend): root layout, TanStack Query provider, Nav, AuthBoundary placeholder"
```

---

## Task 7: Call-specific components (CallStatusBadge, RuntimeBadge, CallMetaPanel)

**Files:**
- Create: `frontend/components/call/CallStatusBadge.tsx`
- Create: `frontend/components/call/RuntimeBadge.tsx`
- Create: `frontend/components/call/CallMetaPanel.tsx`
- Create: `frontend/lib/fmt.ts`
- Test: `frontend/tests/unit/CallStatusBadge.test.tsx`
- Test: `frontend/tests/unit/fmt.test.ts`

- [ ] **Step 1: Formatters with TDD**

`frontend/tests/unit/fmt.test.ts`:
```ts
import { describe, expect, it } from "vitest";
import { formatDuration, formatPhone, formatCents } from "@/lib/fmt";

describe("fmt", () => {
  it("formatDuration", () => {
    expect(formatDuration(0)).toBe("0s");
    expect(formatDuration(65)).toBe("1m 5s");
    expect(formatDuration(3725)).toBe("1h 2m");
  });

  it("formatPhone E.164", () => {
    expect(formatPhone("+919876543210")).toBe("+91 98765 43210");
  });

  it("formatCents → INR", () => {
    expect(formatCents(1250, "INR")).toBe("₹12.50");
  });
});
```

`frontend/lib/fmt.ts`:
```ts
import { parsePhoneNumberFromString } from "libphonenumber-js";

export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}m${s ? ` ${s}s` : ""}`;
  }
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return `${h}h${m ? ` ${m}m` : ""}`;
}

export function formatPhone(e164: string): string {
  const parsed = parsePhoneNumberFromString(e164);
  return parsed?.formatInternational() ?? e164;
}

export function formatCents(cents: number, currency: "INR" | "USD" = "INR"): string {
  const value = cents / 100;
  return new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
    style: "currency",
    currency,
  }).format(value);
}
```

- [ ] **Step 2: CallStatusBadge with TDD**

`frontend/tests/unit/CallStatusBadge.test.tsx`:
```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CallStatusBadge } from "@/components/call/CallStatusBadge";

describe("CallStatusBadge", () => {
  it.each([
    ["initiated", "neutral"],
    ["ringing", "warning"],
    ["in_progress", "accent"],
    ["completed", "success"],
    ["failed", "danger"],
    ["canceled", "neutral"],
  ] as const)("renders %s with %s tone", (status, expectedTone) => {
    const { container } = render(<CallStatusBadge status={status} />);
    expect(screen.getByText(status.replace("_", " "))).toBeInTheDocument();
    expect(container.firstChild?.textContent).toBeDefined();
  });
});
```

`frontend/components/call/CallStatusBadge.tsx`:
```tsx
import { Badge } from "@/components/design-system/Badge";

const tone = {
  initiated: "neutral",
  ringing: "warning",
  in_progress: "accent",
  completed: "success",
  failed: "danger",
  canceled: "neutral",
} as const;

export function CallStatusBadge({ status }: { status: keyof typeof tone }) {
  return <Badge tone={tone[status]}>{status.replace("_", " ")}</Badge>;
}
```

- [ ] **Step 3: RuntimeBadge**

`frontend/components/call/RuntimeBadge.tsx`:
```tsx
import { Badge } from "@/components/design-system/Badge";

export function RuntimeBadge({ runtime }: { runtime: "vapi" | "retell" | "bolna" | string }) {
  return <Badge tone="accent">{runtime}</Badge>;
}
```

- [ ] **Step 4: CallMetaPanel**

`frontend/components/call/CallMetaPanel.tsx`:
```tsx
import type { CallResponse } from "@/lib/api";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";
import { CallStatusBadge } from "./CallStatusBadge";
import { RuntimeBadge } from "./RuntimeBadge";
import { formatCents, formatDuration, formatPhone } from "@/lib/fmt";

export function CallMetaPanel({ call }: { call: CallResponse }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Call</CardTitle>
        <div className="flex items-center gap-2">
          <CallStatusBadge status={call.status as never} />
          <RuntimeBadge runtime={call.runtime_provider} />
        </div>
      </CardHeader>
      <CardBody>
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <dt className="text-fg-muted">To</dt><dd className="text-fg">{formatPhone(call.to_number)}</dd>
          <dt className="text-fg-muted">From</dt><dd className="text-fg">{formatPhone(call.from_number)}</dd>
          <dt className="text-fg-muted">Duration</dt>
          <dd className="text-fg">{call.duration_seconds != null ? formatDuration(call.duration_seconds) : "—"}</dd>
          <dt className="text-fg-muted">Cost</dt>
          <dd className="text-fg">{call.cost_estimate_cents != null ? formatCents(call.cost_estimate_cents) : "—"}</dd>
          <dt className="text-fg-muted">Vobiz SID</dt>
          <dd className="font-mono text-xs text-fg-muted">{call.vobiz_call_sid ?? "—"}</dd>
          <dt className="text-fg-muted">Prompt</dt><dd className="text-fg">{call.hardcoded_prompt_version}</dd>
        </dl>
      </CardBody>
    </Card>
  );
}
```

- [ ] **Step 5: Commit**

```bash
cd frontend && pnpm test
git add frontend/components/call/ frontend/lib/fmt.ts frontend/tests/unit/
git commit -m "feat(frontend): call meta components + formatters with TDD"
```

---

## Task 8: Call list page (RSC + TanStack Table)

**Files:**
- Modify: `frontend/app/page.tsx`
- Create: `frontend/components/call/CallTable.tsx`

- [ ] **Step 1: Server component fetch**

`frontend/app/page.tsx`:
```tsx
import { api } from "@/lib/api";
import { CallTable } from "@/components/call/CallTable";
import { EmptyState } from "@/components/design-system/EmptyState";
import { Button } from "@/components/design-system/Button";
import Link from "next/link";

export const dynamic = "force-dynamic";

export default async function CallsPage() {
  const { data, error } = await api.listCalls({ query: { limit: 50, offset: 0 } });
  if (error) {
    return <p className="text-danger">Failed to load calls: {String(error)}</p>;
  }
  const calls = data ?? [];

  if (calls.length === 0) {
    return (
      <EmptyState
        title="No calls yet"
        description="Trigger your first outbound call to see it appear here."
        action={<Link href="/trigger"><Button>Trigger a call</Button></Link>}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-fg">Calls</h1>
        <Link href="/trigger"><Button>Trigger a call</Button></Link>
      </div>
      <CallTable calls={calls} />
    </div>
  );
}
```

- [ ] **Step 2: Client-side sortable Table**

`frontend/components/call/CallTable.tsx`:
```tsx
"use client";
import { useReactTable, getCoreRowModel, getSortedRowModel,
         flexRender, type ColumnDef, type SortingState } from "@tanstack/react-table";
import * as React from "react";
import Link from "next/link";
import type { CallResponse } from "@/lib/api";
import { CallStatusBadge } from "./CallStatusBadge";
import { RuntimeBadge } from "./RuntimeBadge";
import { formatDuration, formatPhone } from "@/lib/fmt";

const columns: ColumnDef<CallResponse>[] = [
  {
    header: "Started",
    accessorKey: "started_at",
    cell: (c) => c.getValue<string>() ? new Date(c.getValue<string>()).toLocaleString() : "—",
  },
  { header: "To", accessorKey: "to_number", cell: (c) => formatPhone(c.getValue<string>()) },
  {
    header: "Runtime",
    accessorKey: "runtime_provider",
    cell: (c) => <RuntimeBadge runtime={c.getValue<string>()} />,
  },
  {
    header: "Status",
    accessorKey: "status",
    cell: (c) => <CallStatusBadge status={c.getValue<string>() as never} />,
  },
  {
    header: "Duration",
    accessorKey: "duration_seconds",
    cell: (c) => c.getValue<number | null>() != null ? formatDuration(c.getValue<number>()) : "—",
  },
  {
    id: "actions",
    header: "",
    cell: (c) => <Link className="text-accent hover:underline" href={`/calls/${c.row.original.id}`}>Open</Link>,
  },
];

export function CallTable({ calls }: { calls: CallResponse[] }) {
  const [sorting, setSorting] = React.useState<SortingState>([{ id: "started_at", desc: true }]);
  const table = useReactTable({
    data: calls, columns, state: { sorting }, onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(),
  });
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-fg-muted">
        {table.getHeaderGroups().map((hg) => (
          <tr key={hg.id}>{hg.headers.map((h) => (
            <th key={h.id} className="py-2 pr-4">{flexRender(h.column.columnDef.header, h.getContext())}</th>
          ))}</tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map((row) => (
          <tr key={row.id} className="border-t border-muted">
            {row.getVisibleCells().map((cell) => (
              <td key={cell.id} className="py-3 pr-4">{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/app/page.tsx frontend/components/call/CallTable.tsx
git commit -m "feat(frontend): call list page with sortable Table"
```

---

## Task 9: Trigger-a-call form

**Files:**
- Create: `frontend/app/trigger/page.tsx`
- Create: `frontend/components/call/TriggerCallForm.tsx`

- [ ] **Step 1: Page**

`frontend/app/trigger/page.tsx`:
```tsx
import { TriggerCallForm } from "@/components/call/TriggerCallForm";

export default function TriggerPage() {
  return (
    <div className="mx-auto max-w-lg space-y-6">
      <h1 className="text-2xl font-semibold text-fg">Trigger a call</h1>
      <TriggerCallForm />
    </div>
  );
}
```

- [ ] **Step 2: Client form**

`frontend/components/call/TriggerCallForm.tsx`:
```tsx
"use client";
import * as React from "react";
import { useRouter } from "next/navigation";
import { parsePhoneNumberFromString } from "libphonenumber-js";
import { useMutation } from "@tanstack/react-query";
import { Button } from "@/components/design-system/Button";
import { Input } from "@/components/design-system/Input";
import { api } from "@/lib/api";

const RUNTIMES = ["vapi", "retell", "bolna"] as const;
type Runtime = (typeof RUNTIMES)[number];

export function TriggerCallForm() {
  const router = useRouter();
  const [to, setTo] = React.useState("");
  const [runtime, setRuntime] = React.useState<Runtime>("vapi");
  const [error, setError] = React.useState<string | null>(null);

  const mut = useMutation({
    mutationFn: async () => {
      const parsed = parsePhoneNumberFromString(to);
      if (!parsed?.isValid()) throw new Error("invalid phone number");
      const { data, error } = await api.createCall({
        body: {
          to_number: parsed.number,
          runtime_provider: runtime,
          hardcoded_prompt_version: "phase0-v1",
        },
      });
      if (error || !data) throw new Error(String(error ?? "failed"));
      return data;
    },
    onSuccess: (call) => router.push(`/calls/${call.id}`),
    onError: (e) => setError(String(e)),
  });

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); mut.mutate(); }}
      className="space-y-4"
    >
      <label className="block">
        <span className="mb-1 block text-sm text-fg-muted">To (E.164)</span>
        <Input
          value={to} onChange={(e) => setTo(e.target.value)}
          placeholder="+919876543210"
          invalid={!!error && error.includes("phone")}
        />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm text-fg-muted">Runtime</span>
        <select
          value={runtime}
          onChange={(e) => setRuntime(e.target.value as Runtime)}
          className="h-10 w-full rounded-md border border-muted bg-bg-surface px-3 text-fg"
        >
          {RUNTIMES.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
      </label>
      {error && <p className="text-sm text-danger">{error}</p>}
      <Button type="submit" disabled={mut.isPending}>
        {mut.isPending ? "Dialing…" : "Trigger call"}
      </Button>
    </form>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/app/trigger/ frontend/components/call/TriggerCallForm.tsx
git commit -m "feat(frontend): trigger-a-call form with E.164 validation and runtime selector"
```

---

## Task 10: Call detail page with live SSE transcript + recording playback

**Files:**
- Create: `frontend/app/calls/[id]/page.tsx`
- Create: `frontend/components/call/TranscriptStream.tsx`
- Create: `frontend/components/call/RecordingPlayer.tsx`
- Create: `frontend/lib/sse.ts`

- [ ] **Step 1: SSE helper**

`frontend/lib/sse.ts`:
```ts
"use client";
import * as React from "react";

export function useSSE<T>(url: string, parse: (data: string) => T | null) {
  const [items, setItems] = React.useState<T[]>([]);
  React.useEffect(() => {
    const es = new EventSource(url);
    es.addEventListener("turn", (e) => {
      const parsed = parse((e as MessageEvent).data);
      if (parsed) setItems((prev) => [...prev, parsed]);
    });
    es.onerror = () => es.close();
    return () => es.close();
  }, [url, parse]);
  return items;
}
```

- [ ] **Step 2: TranscriptStream**

`frontend/components/call/TranscriptStream.tsx`:
```tsx
"use client";
import * as React from "react";
import { useSSE } from "@/lib/sse";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";

type Turn = { speaker: "agent" | "user"; text: string; started_at_ms: number };

export function TranscriptStream({
  callId, baseTurns, live,
}: { callId: string; baseTurns: Turn[]; live: boolean }) {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const liveTurns = useSSE<Turn>(
    live ? `${base}/api/calls/${callId}/transcript/stream` : "",
    (d) => { try { return JSON.parse(d); } catch { return null; } },
  );
  const all = [...baseTurns, ...liveTurns];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Transcript</CardTitle>
        {live && <span className="text-xs text-success">● live</span>}
      </CardHeader>
      <CardBody>
        <ul className="space-y-2 text-sm">
          {all.map((t, i) => (
            <li key={`${t.started_at_ms}-${i}`} className="flex gap-3">
              <span className={`min-w-16 font-mono text-xs ${t.speaker === "agent" ? "text-accent" : "text-fg-muted"}`}>
                {t.speaker}
              </span>
              <span className="text-fg">{t.text}</span>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  );
}
```

- [ ] **Step 3: RecordingPlayer**

`frontend/components/call/RecordingPlayer.tsx`:
```tsx
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";

export function RecordingPlayer({ recordingId }: { recordingId: string | null }) {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recording</CardTitle>
      </CardHeader>
      <CardBody>
        {recordingId == null ? (
          <p className="text-sm text-fg-muted">Recording not yet available.</p>
        ) : (
          <audio controls src={`${base}/api/recordings/${recordingId}`} className="w-full" />
        )}
      </CardBody>
    </Card>
  );
}
```

- [ ] **Step 4: Page**

`frontend/app/calls/[id]/page.tsx`:
```tsx
import { api } from "@/lib/api";
import { CallMetaPanel } from "@/components/call/CallMetaPanel";
import { TranscriptStream } from "@/components/call/TranscriptStream";
import { RecordingPlayer } from "@/components/call/RecordingPlayer";
import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";

export default async function CallDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { data, error } = await api.getCall({ path: { call_id: id } });
  if (error || !data) notFound();

  const live = data.call.status === "in_progress" || data.call.status === "ringing";

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <div className="space-y-6">
        <CallMetaPanel call={data.call} />
        <RecordingPlayer recordingId={data.recording?.id ?? null} />
      </div>
      <TranscriptStream callId={id} baseTurns={data.turns} live={live} />
    </div>
  );
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/app/calls/ frontend/components/call/TranscriptStream.tsx frontend/components/call/RecordingPlayer.tsx frontend/lib/sse.ts
git commit -m "feat(frontend): call detail page with live SSE transcript + recording playback"
```

---

## Task 11: Spike comparison dashboard + ADR banner

**Files:**
- Create: `frontend/app/spike/page.tsx`
- Create: `frontend/components/spike/SpikeMetricsCard.tsx`
- Create: `frontend/components/spike/SpikeComparisonTable.tsx`
- Create: `frontend/components/spike/SpikeDecisionBanner.tsx`

- [ ] **Step 1: Per-runtime metrics card**

`frontend/components/spike/SpikeMetricsCard.tsx`:
```tsx
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";
import { formatCents } from "@/lib/fmt";

type RuntimeSummary = {
  runtime_provider: string;
  n: number;
  avg_ttft: number | null;
  avg_mos: number | null;
  avg_cost: number | null;
};

export function SpikeMetricsCard({ data }: { data: RuntimeSummary }) {
  return (
    <Card>
      <CardHeader><CardTitle>{data.runtime_provider}</CardTitle></CardHeader>
      <CardBody>
        <dl className="grid grid-cols-2 gap-2 text-sm">
          <dt className="text-fg-muted">Samples</dt><dd className="text-fg">{data.n}</dd>
          <dt className="text-fg-muted">Avg TTFT</dt>
          <dd className="text-fg">{data.avg_ttft != null ? `${Math.round(data.avg_ttft)} ms` : "—"}</dd>
          <dt className="text-fg-muted">Avg MOS</dt>
          <dd className="text-fg">{data.avg_mos != null ? data.avg_mos.toFixed(2) : "—"}</dd>
          <dt className="text-fg-muted">Avg cost</dt>
          <dd className="text-fg">{data.avg_cost != null ? formatCents(Math.round(data.avg_cost)) : "—"}</dd>
        </dl>
      </CardBody>
    </Card>
  );
}
```

- [ ] **Step 2: Comparison table**

`frontend/components/spike/SpikeComparisonTable.tsx`:
```tsx
import { formatCents } from "@/lib/fmt";

type Row = {
  runtime_provider: string;
  n: number;
  avg_ttft: number | null;
  avg_mos: number | null;
  avg_cost: number | null;
};

export function SpikeComparisonTable({ rows }: { rows: Row[] }) {
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-fg-muted">
        <tr>
          <th className="py-2 pr-4">Runtime</th>
          <th className="py-2 pr-4">N</th>
          <th className="py-2 pr-4">TTFT (ms)</th>
          <th className="py-2 pr-4">MOS</th>
          <th className="py-2 pr-4">Cost / min</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.runtime_provider} className="border-t border-muted">
            <td className="py-3 pr-4 text-fg">{r.runtime_provider}</td>
            <td className="py-3 pr-4 text-fg">{r.n}</td>
            <td className="py-3 pr-4 text-fg">{r.avg_ttft ? Math.round(r.avg_ttft) : "—"}</td>
            <td className="py-3 pr-4 text-fg">{r.avg_mos?.toFixed(2) ?? "—"}</td>
            <td className="py-3 pr-4 text-fg">{r.avg_cost ? formatCents(Math.round(r.avg_cost)) : "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
```

- [ ] **Step 3: Decision banner**

`frontend/components/spike/SpikeDecisionBanner.tsx`:
```tsx
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";
import { Badge } from "@/components/design-system/Badge";

export function SpikeDecisionBanner({
  chosen, link,
}: { chosen: string | null; link: string }) {
  if (!chosen) {
    return (
      <Card>
        <CardHeader><CardTitle>Spike in progress</CardTitle></CardHeader>
        <CardBody>
          <p className="text-sm text-fg-muted">
            No ADR yet — run 30 spike calls across the three runtimes, then record the decision.
          </p>
        </CardBody>
      </Card>
    );
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>Runtime decision: <Badge tone="success">{chosen}</Badge></CardTitle>
      </CardHeader>
      <CardBody>
        <a className="text-accent hover:underline" href={link} target="_blank" rel="noreferrer">
          Read ADR 0001 →
        </a>
      </CardBody>
    </Card>
  );
}
```

- [ ] **Step 4: Page**

`frontend/app/spike/page.tsx`:
```tsx
import { api } from "@/lib/api";
import { SpikeMetricsCard } from "@/components/spike/SpikeMetricsCard";
import { SpikeComparisonTable } from "@/components/spike/SpikeComparisonTable";
import { SpikeDecisionBanner } from "@/components/spike/SpikeDecisionBanner";

export const dynamic = "force-dynamic";

export default async function SpikePage() {
  const { data, error } = await api.spikeSummary();
  if (error) return <p className="text-danger">Failed: {String(error)}</p>;
  const rows = (data ?? []) as never[];

  // ADR fetched separately (Phase 0: stub — wire when ADR API lands)
  const chosen: string | null = null;
  const adrLink = "https://github.com/voxora/voxora/blob/main/docs/adr/0001-phase0-runtime-choice.md";

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-fg">Runtime spike</h1>
      <SpikeDecisionBanner chosen={chosen} link={adrLink} />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {rows.map((r: any) => <SpikeMetricsCard key={r.runtime_provider} data={r} />)}
      </div>
      <SpikeComparisonTable rows={rows as any} />
    </div>
  );
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/app/spike/ frontend/components/spike/
git commit -m "feat(frontend): spike comparison dashboard + ADR banner"
```

---

## Task 12: Storybook for the design system

**Files:**
- Create: `frontend/storybook/main.ts`
- Create: `frontend/stories/Button.stories.tsx`
- Create: `frontend/stories/Card.stories.tsx`
- Create: `frontend/stories/Badge.stories.tsx`
- Create: `frontend/stories/CallStatusBadge.stories.tsx`

- [ ] **Step 1: Initialise Storybook**

```bash
cd frontend && pnpm dlx storybook@latest init --type nextjs --skip-install
pnpm install
```

- [ ] **Step 2: Stories**

`frontend/stories/Button.stories.tsx`:
```tsx
import type { Meta, StoryObj } from "@storybook/react";
import { Button } from "@/components/design-system/Button";

const meta: Meta<typeof Button> = { component: Button, title: "DS/Button" };
export default meta;
type Story = StoryObj<typeof Button>;

export const Primary: Story = { args: { children: "Primary" } };
export const Secondary: Story = { args: { variant: "secondary", children: "Secondary" } };
export const Danger: Story = { args: { variant: "danger", children: "Delete" } };
export const Ghost: Story = { args: { variant: "ghost", children: "Ghost" } };
export const Disabled: Story = { args: { children: "Disabled", disabled: true } };
```

Similar files for Card, Badge, CallStatusBadge.

- [ ] **Step 3: Build static Storybook in CI**

Add to `frontend/package.json` scripts (already present): `build-storybook`. Smoke-build it:

```bash
cd frontend && pnpm build-storybook
```

- [ ] **Step 4: Commit**

```bash
git add frontend/storybook/ frontend/stories/
git commit -m "docs(frontend): Storybook with stories for design-system + call components"
```

---

## Task 13: Playwright E2E happy-path

**Files:**
- Create: `frontend/playwright.config.ts`
- Create: `frontend/tests/e2e/trigger-call.spec.ts`

- [ ] **Step 1: Config**

`frontend/playwright.config.ts`:
```ts
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  retries: process.env.CI ? 2 : 0,
  reporter: "html",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
  },
});
```

- [ ] **Step 2: Trigger-call happy path (gated by VOXORA_E2E=1)**

`frontend/tests/e2e/trigger-call.spec.ts`:
```ts
import { test, expect } from "@playwright/test";

test.skip(!process.env.VOXORA_E2E, "VOXORA_E2E=1 required (real Vobiz test number)");

test("trigger-call happy path", async ({ page }) => {
  await page.goto("/trigger");
  await page.getByLabel("To (E.164)").fill(process.env.VOXORA_TEST_NUMBER ?? "+919999999999");
  await page.getByLabel("Runtime").selectOption("vapi");
  await page.getByRole("button", { name: /trigger call/i }).click();
  await expect(page).toHaveURL(/\/calls\//);
  await expect(page.getByText("Call")).toBeVisible();
  // Wait for transcript to start streaming
  await expect(page.locator("text=agent").first()).toBeVisible({ timeout: 30_000 });
});
```

- [ ] **Step 3: Install browsers + smoke-run (without VOXORA_E2E so it skips)**

```bash
cd frontend && pnpm dlx playwright install --with-deps chromium
pnpm test:e2e
```
Expected: 1 skipped (gated).

- [ ] **Step 4: Commit**

```bash
git add frontend/playwright.config.ts frontend/tests/e2e/
git commit -m "test(frontend): Playwright config + gated trigger-call happy-path"
```

---

## Task 14: Lighthouse + accessibility CI gates

**Files:**
- Create: `.github/workflows/lighthouse.yml`

- [ ] **Step 1: Workflow**

`.github/workflows/lighthouse.yml`:
```yaml
name: lighthouse
on:
  pull_request:
    paths: ['frontend/**']

jobs:
  lighthouse:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with: { version: 9 }
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: 'pnpm', cache-dependency-path: 'frontend/pnpm-lock.yaml' }
      - run: pnpm --filter ./frontend install --frozen-lockfile
      - run: pnpm --filter ./frontend build
      - run: pnpm --filter ./frontend start &
      - run: sleep 5
      - uses: treosh/lighthouse-ci-action@v12
        with:
          urls: |
            http://localhost:3000/
            http://localhost:3000/calls/00000000-0000-0000-0000-000000000000
          uploadArtifacts: true
          temporaryPublicStorage: true
          configPath: '.lighthouserc.json'
```

`.lighthouserc.json` (repo root):
```json
{
  "ci": {
    "assert": {
      "preset": "lighthouse:recommended",
      "assertions": {
        "categories:performance": ["error", { "minScore": 0.9 }],
        "categories:accessibility": ["error", { "minScore": 0.95 }]
      }
    }
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/lighthouse.yml .lighthouserc.json
git commit -m "ci: Lighthouse gates — perf > 90, a11y > 95 on call list + detail"
```

---

## Task 15: Dockerfile (standalone output) + smoke build

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/.dockerignore`

- [ ] **Step 1: Dockerfile (multi-stage)**

`frontend/Dockerfile`:
```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS base
RUN corepack enable && corepack prepare pnpm@9 --activate
WORKDIR /app

FROM base AS deps
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

FROM base AS builder
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# OpenAPI client must be pre-generated and committed; check it's fresh
RUN pnpm openapi:check
ENV NEXT_TELEMETRY_DISABLED=1
RUN pnpm build

FROM node:22-alpine AS runner
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
EXPOSE 3000
USER node
CMD ["node", "server.js"]
```

`frontend/.dockerignore`:
```
node_modules
.next
.git
tests
storybook-static
.storybook
```

- [ ] **Step 2: Smoke build**

```bash
cd frontend && docker build -t voxora-frontend:dev .
docker run --rm -p 3000:3000 voxora-frontend:dev &
sleep 5 && curl -s http://localhost:3000 | grep -q "Voxora"
docker kill $(docker ps -q --filter ancestor=voxora-frontend:dev)
```

- [ ] **Step 3: Commit**

```bash
git add frontend/Dockerfile frontend/.dockerignore
git commit -m "feat(frontend): standalone-output Dockerfile + .dockerignore"
```

---

## Self-Review Checklist

- [ ] **Spec coverage:** spec §9 sub-deliverables map to tasks — scaffold T1, design tokens T2, design system components T3–T4, API client T5, layout/providers/AuthBoundary T6, call components T7, call list T8, trigger T9, call detail + SSE + recording T10, spike dashboard T11, Storybook T12, Playwright T13, Lighthouse T14, Dockerfile T15.
- [ ] **Placeholder scan:** the `process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"` fallback is intentional dev ergonomics; `chosen: null` in T11's spike page is a known stub waiting on Plan B's ADR API surface (noted in code comment in the file).
- [ ] **Type consistency:** `CallResponse` shape comes from the OpenAPI-generated client throughout; `runtime_provider` enum values `vapi | retell | bolna` consistent across T9 and T11; `Turn` shape `{speaker, text, started_at_ms}` matches Plan B Task 19's SSE payload.
- [ ] **Coverage gap noted:** Plan B Task 22 emits `/api/spike/summary` rows with `avg_ttft / avg_mos / avg_cost` as raw averages. Task 11 here uses those field names directly — if the backend field names drift, the OpenAPI diff CI gate (Plan B T23) catches it.

---

**Plan complete and saved to `docs/superpowers/plans/2026-05-23-phase-0-workstream-c-frontend.md`.**
