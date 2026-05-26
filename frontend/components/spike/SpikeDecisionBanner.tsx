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
