import { describe, expect, it } from "vitest";
import { tokens } from "@/lib/design-tokens";

describe("design tokens", () => {
  it("has the 4-base spacing scale", () => {
    expect(tokens.spacing[1]).toBe("0.25rem");
    expect(tokens.spacing[4]).toBe("1rem");
    expect(tokens.spacing[8]).toBe("2rem");
  });

  it("has a complete color scale per role", () => {
    for (const role of ["bg", "fg", "muted", "accent", "danger", "success"] as const) {
      expect(tokens.color[role]).toBeDefined();
    }
  });

  it("typography scale uses a consistent ratio", () => {
    expect(tokens.font.size.base).toBe("1rem");
    expect(tokens.font.size.lg).toBe("1.125rem");
  });
});
