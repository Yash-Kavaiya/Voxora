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
