/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "#f8fafc",
        card: "#ffffff",
        border: "#e2e8f0",
        primary: "#1e40af",
        secondary: "#0f172a",
        accent: "#38bdf8",
        muted: "#64748b",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
