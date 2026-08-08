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
          <dt className="text-fg-muted">Prompt</dt>
          <dd className="text-fg">{call.hardcoded_prompt_version ?? "—"}</dd>
        </dl>
      </CardBody>
    </Card>
  );
}
