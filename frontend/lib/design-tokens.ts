export const tokens = {
  spacing: {
    0: "0",
    1: "0.25rem",
    2: "0.5rem",
    3: "0.75rem",
    4: "1rem",
    6: "1.5rem",
    8: "2rem",
    12: "3rem",
    16: "4rem",
  },
  color: {
    bg:       { DEFAULT: "#0b0c0f", surface: "#15171c", elevated: "#1c1f26" },
    fg:       { DEFAULT: "#e7e9ee", muted: "#9aa1ad", subtle: "#6b7280" },
    muted:    { DEFAULT: "#2a2d34", hover: "#34373f" },
    accent:   { DEFAULT: "#7c5cff", hover: "#8c6dff", subtle: "#2c2553" },
    danger:   { DEFAULT: "#ef4444", subtle: "#3b1d1d" },
    success:  { DEFAULT: "#22c55e", subtle: "#0f3b22" },
    warning:  { DEFAULT: "#f59e0b", subtle: "#3b2906" },
  },
  font: {
    family: {
      sans: "Inter, ui-sans-serif, system-ui",
      mono: "JetBrains Mono, ui-monospace, monospace",
    },
    size: {
      xs:   "0.75rem",
      sm:   "0.875rem",
      base: "1rem",
      lg:   "1.125rem",
      xl:   "1.25rem",
      "2xl":"1.5rem",
      "3xl":"1.875rem",
    },
    weight: { regular: "400", medium: "500", semibold: "600", bold: "700" },
  },
  radius: { sm: "0.25rem", md: "0.5rem", lg: "0.75rem", xl: "1rem", pill: "9999px" },
  motion: { fast: "100ms", base: "180ms", slow: "260ms" },
} as const;

export type Tokens = typeof tokens;
