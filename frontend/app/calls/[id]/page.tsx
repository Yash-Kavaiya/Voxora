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
