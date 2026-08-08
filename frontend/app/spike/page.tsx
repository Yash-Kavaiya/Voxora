import { api } from "@/lib/api";
import { SpikeMetricsCard } from "@/components/spike/SpikeMetricsCard";
import { SpikeComparisonTable } from "@/components/spike/SpikeComparisonTable";
import { SpikeDecisionBanner } from "@/components/spike/SpikeDecisionBanner";

export const dynamic = "force-dynamic";

export default async function SpikePage() {
  const [{ data, error }, decisionResult] = await Promise.all([
    api.spikeSummary(),
    api.spikeDecision(),
  ]);

  if (error) return <p className="text-danger">Failed: {String(error)}</p>;
  const rows = data ?? [];
  const chosen = decisionResult.data?.chosen ?? null;
  const adrLink = decisionResult.data?.link ?? "https://github.com/voxora/voxora/blob/main/docs/adr/0001-phase0-runtime-choice.md";

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-fg">Runtime spike</h1>
      <SpikeDecisionBanner chosen={chosen} link={adrLink} />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {rows.map((r) => <SpikeMetricsCard key={r.runtime_provider} data={r} />)}
      </div>
      <SpikeComparisonTable rows={rows} />
    </div>
  );
}
