import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { EmptyState } from "@/components/design-system/EmptyState";

describe("EmptyState", () => {
  it("renders title", () => {
    render(<EmptyState title="nothing" />);
    expect(screen.getByText("nothing")).toBeInTheDocument();
  });

  it("renders description and action when provided", () => {
    render(
      <EmptyState
        title="empty"
        description="add one"
        action={<button>click</button>}
      />,
    );
    expect(screen.getByText("add one")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "click" })).toBeInTheDocument();
  });
});
