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
