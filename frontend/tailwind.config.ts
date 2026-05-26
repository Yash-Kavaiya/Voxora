import type { Config } from "tailwindcss";
import { tokens } from "./lib/design-tokens";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./stories/**/*.{ts,tsx}"],
  theme: {
    extend: {
      spacing: tokens.spacing,
      colors: tokens.color,
      fontFamily: tokens.font.family,
      fontSize: tokens.font.size,
      borderRadius: tokens.radius,
      transitionDuration: tokens.motion,
    },
  },
  plugins: [],
};

export default config;
