import { describe, expect, it } from "vitest";
import { formatDuration, formatPhone, formatCents } from "@/lib/fmt";

describe("fmt", () => {
  it("formatDuration", () => {
    expect(formatDuration(0)).toBe("0s");
    expect(formatDuration(65)).toBe("1m 5s");
    expect(formatDuration(3725)).toBe("1h 2m");
  });

  it("formatPhone E.164", () => {
    expect(formatPhone("+919876543210")).toBe("+91 98765 43210");
  });

  it("formatCents → INR", () => {
    expect(formatCents(1250, "INR")).toBe("₹12.50");
  });
});
