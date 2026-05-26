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
