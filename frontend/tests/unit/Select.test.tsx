import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Select, SelectItem } from "@/components/design-system/Select";

describe("Select", () => {
  it("renders trigger with placeholder", () => {
    render(
      <Select placeholder="pick one">
        <SelectItem value="a">A</SelectItem>
      </Select>,
    );
    expect(screen.getByText("pick one")).toBeInTheDocument();
  });

  it("opens menu on click and calls onValueChange on item select", async () => {
    const onValueChange = vi.fn();
    render(
      <Select placeholder="pick" onValueChange={onValueChange}>
        <SelectItem value="a">Alpha</SelectItem>
        <SelectItem value="b">Beta</SelectItem>
      </Select>,
    );
    const trigger = screen.getByRole("combobox");
    await userEvent.click(trigger);
    const opt = await screen.findByText("Beta");
    await userEvent.click(opt);
    expect(onValueChange).toHaveBeenCalledWith("b");
  });
});
