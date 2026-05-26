import { Badge } from "@/components/design-system/Badge";

const tone = {
  initiated: "neutral",
  ringing: "warning",
  in_progress: "accent",
  completed: "success",
  failed: "danger",
  canceled: "neutral",
} as const;

export function CallStatusBadge({ status }: { status: keyof typeof tone }) {
  return <Badge tone={tone[status]}>{status.replace("_", " ")}</Badge>;
}
