/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: "#252521",
        paper: "#f7f5f0",
        tomato: "#d84b35",
        saffron: "#e5a331",
      },
      fontFamily: {
        sans: ["Inter", "sans-serif"],
        display: ["DM Serif Display", "serif"],
      },
    },
  },
  plugins: [],
};
