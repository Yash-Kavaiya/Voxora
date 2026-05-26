import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Input } from "@/components/design-system/Input";

describe("Input", () => {
  it("renders", () => {
    render(<Input placeholder="email" />);
    expect(screen.getByPlaceholderText("email")).toBeInTheDocument();
  });

  it("accepts value and fires onChange", async () => {
    const onChange = vi.fn();
    render(<Input placeholder="x" onChange={onChange} />);
    await userEvent.type(screen.getByPlaceholderText("x"), "ab");
    expect(onChange).toHaveBeenCalled();
  });

  it("applies invalid border when invalid", () => {
    render(<Input invalid placeholder="z" />);
    expect(screen.getByPlaceholderText("z").className).toMatch(/border-danger/);
  });
});
