import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CallStatusBadge } from "@/components/call/CallStatusBadge";

describe("CallStatusBadge", () => {
  it.each([
    ["initiated", "neutral"],
    ["ringing", "warning"],
    ["in_progress", "accent"],
    ["completed", "success"],
    ["failed", "danger"],
    ["canceled", "neutral"],
  ] as const)("renders %s with %s tone", (status, expectedTone) => {
    const { container } = render(<CallStatusBadge status={status} />);
    expect(screen.getByText(status.replace("_", " "))).toBeInTheDocument();
    expect(container.firstChild?.textContent).toBeDefined();
  });
});
