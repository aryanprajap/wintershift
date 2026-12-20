/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F4F7FB",
        surface: "#FFFFFF",
        ink: {
          DEFAULT: "#1E293B",
          secondary: "#526074",
          muted: "#7B889B",
        },
        mist: {
          50: "#F8FAFD",
          100: "#F1F5FA",
          200: "#E3E9F2",
          300: "#CBD5E4",
        },
        arctic: {
          950: "#F4F7FB",
          900: "#FFFFFF",
          800: "#EEF3F9",
          700: "#DDE6F1",
          600: "#C3D1E2",
        },
        frost: {
          50: "#EFF4FA",
          100: "#E2EBF6",
          200: "#C8DAEE",
          400: "#6C90C2",
          500: "#4A6FA5",
          600: "#3B5B8A",
        },
        pastel: {
          ice: "#EAF1F9",
          lavender: "#F0EDFA",
          mint: "#E8F5EE",
          peach: "#FDEEE4",
          butter: "#FEF6E4",
          rose: "#FCE8EC",
        },
        risk: {
          low: "#3D8B68",
          moderate: "#C68B2C",
          high: "#CC6E38",
          critical: "#C24B5F",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(30, 41, 59, 0.04), 0 8px 24px -12px rgba(74, 111, 165, 0.14)",
        card: "0 1px 3px rgba(30, 41, 59, 0.05), 0 1px 2px rgba(30, 41, 59, 0.03)",
        pop: "0 18px 40px -16px rgba(30, 41, 59, 0.22)",
      },
    },
  },
  plugins: [],
};
