/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          green: "#00DF82",
          greenDark: "#00B86B",
          greenSoft: "#E6FCF2",
          orange: "#FF8C00",
          orangeSoft: "#FFF3E0",
          bg: "#F8FAFC",
          ink: "#0F172A",
          muted: "#64748B",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "sans-serif"],
      },
    },
  },
  plugins: [],
};
