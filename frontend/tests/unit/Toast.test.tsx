import { render, screen, act } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Toaster, useToast } from "@/components/design-system/Toast";

function Harness() {
  const { toast } = useToast();
  return (
    <button onClick={() => toast({ title: "hello-toast" })}>fire</button>
  );
}

describe("Toast", () => {
  it("useToast returns toast fn that adds a toast to the DOM", async () => {
    render(
      <Toaster>
        <Harness />
      </Toaster>,
    );
    await act(async () => {
      screen.getByRole("button", { name: "fire" }).click();
    });
    expect(await screen.findByText("hello-toast")).toBeInTheDocument();
  });
});
