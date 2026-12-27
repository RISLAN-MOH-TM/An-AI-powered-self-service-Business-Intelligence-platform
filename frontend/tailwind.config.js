/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        paper: "var(--bg-page)",
        surface: "var(--bg-surface)",
        "surface-muted": "var(--bg-surface-muted)",
        line: "var(--border-line)",
        "line-strong": "var(--border-strong)",
        ink: "var(--text-ink)",
        muted: "var(--text-muted)",
        ledger: {
          50: "var(--accent-soft)",
          100: "var(--accent-soft-strong)",
          200: "var(--accent-border)",
          400: "var(--accent-bright)",
          500: "var(--accent-hover)",
          600: "var(--accent-primary)",
          700: "var(--accent-text)",
          800: "var(--accent-text-strong)",
          900: "var(--bg-code)",
        },
        shield: {
          50: "var(--shield-soft)",
          200: "var(--shield-border)",
          400: "var(--shield-text)",
          500: "var(--shield-solid)",
        },
        signal: {
          50: "var(--signal-soft)",
          200: "var(--signal-border)",
          600: "var(--signal-solid)",
          700: "var(--signal-text)",
        },
        risk: {
          50: "var(--risk-soft)",
          200: "var(--risk-border)",
          600: "var(--risk-solid)",
          700: "var(--risk-text)",
        },
      },
      fontFamily: {
        display: ['"Space Grotesk"', '"Inter"', "system-ui", "sans-serif"],
        sans: ['"Inter"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
