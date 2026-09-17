/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Command-center palette used across all dashboard pages.
        crisis: {
          low: "#22c55e",       // green  — normal
          medium: "#eab308",    // yellow — watch
          high: "#f97316",      // orange — elevated
          critical: "#ef4444",  // red    — critical
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
