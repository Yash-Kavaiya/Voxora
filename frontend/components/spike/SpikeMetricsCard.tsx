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
