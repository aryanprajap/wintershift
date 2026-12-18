/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        arctic: {
          950: "#060B14",
          900: "#0B1220",
          800: "#111C2E",
          700: "#1A2942",
          600: "#263B5E",
        },
        frost: {
          400: "#38BDF8",
          500: "#0EA5E9",
          600: "#0284C7",
        },
        risk: {
          low: "#22C55E",
          moderate: "#F59E0B",
          high: "#F97316",
          critical: "#EF4444",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
