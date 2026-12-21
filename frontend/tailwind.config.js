/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          bg: "#F8FAFC",
          card: "#FFFFFF",
          border: "#E2E8F0",
          navy: "#0F2942",
          teal: "#0F766E",
        },
        semaforo: {
          bajo: "#15803D",
          moderado: "#D97706",
          alerta: "#EA580C",
          alta: "#DC2626",
        },
      },
    },
  },
  plugins: [],
};
