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
