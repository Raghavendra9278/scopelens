import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        charcoal: "#11191B",
        paper: "#F5F2E9",
        "paper-dark": "#EAE4D3",
        tealbrand: "#116567",
        terracotta: "#C94F37",
        slateMuted: "#929B99",
        confirmed: {
          bg: "#E6F2EC",
          text: "#1F6B4E",
          border: "#B7D9C8",
        },
        amberwarn: {
          bg: "#FBF2DF",
          text: "#8F5A0E",
          border: "#EAD2A2",
        },
        riskred: {
          bg: "#FBEAE6",
          text: "#A6331E",
          border: "#EABFB5",
        },
      },
      fontFamily: {
        serif: ["var(--font-serif)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
