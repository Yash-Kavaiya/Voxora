import { Badge } from "@/components/design-system/Badge";

export function RuntimeBadge({ runtime }: { runtime: "vapi" | "retell" | "bolna" | string }) {
  return <Badge tone="accent">{runtime}</Badge>;
}
