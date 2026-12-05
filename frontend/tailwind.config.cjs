/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: "var(--bg-canvas)",
        card: "var(--bg-card)",
        border: "var(--border-subtle)",
        fire: "#EA580C",
        fireDark: "#C2410C",
        alertRed: "#E11D48",
        alertLight: "#FFE4E6",
        cyan: "#0891B2",
        cyanLight: "#ECFEFF",
        green: "#059669",
        greenLight: "#D1FAE5",
        muted: "var(--text-muted)",
        mutedLight: "var(--text-secondary)",
        orange: "#F97316",
        yellow: "#EAB308",
      },
      fontFamily: {
        display: ["Inter", "system-ui", "sans-serif"],
        mono: ["SF Mono", "Fira Mono", "monospace"],
      },
    },
  },
  plugins: [],
}
