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
