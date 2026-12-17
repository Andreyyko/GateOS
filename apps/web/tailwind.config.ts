import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        gateos: {
          bg: "#0b0f14",
          panel: "#121821",
          border: "#1e2a3a",
          accent: "#3d9cf0",
          warn: "#e8a838",
          danger: "#e24b4b",
          ok: "#3ecf8e",
          muted: "#8b9bb4",
        },
      },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "IBM Plex Sans", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "IBM Plex Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
