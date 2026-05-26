import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Badge } from "@/components/design-system/Badge";

describe("Badge", () => {
  it("renders children", () => {
    render(<Badge>new</Badge>);
    expect(screen.getByText("new")).toBeInTheDocument();
  });

  it("applies tone className", () => {
    render(<Badge tone="success">ok</Badge>);
    expect(screen.getByText("ok").className).toMatch(/success/);
  });

  it("defaults to neutral tone", () => {
    render(<Badge>default</Badge>);
    expect(screen.getByText("default").className).toMatch(/bg-muted/);
  });
});
