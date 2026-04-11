/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}"
  ],
  theme: {
    extend: {
      colors: {
        basir: {
          forest: "#054239",
          forestDeep: "#002623",
          wheat: "#b9a779",
          umber: "#6b1f2a",
          smoke: "#f3f1ea",
          ink: "#161616"
        }
      },
      boxShadow: {
        panel: "0 18px 45px rgba(0, 38, 35, 0.15)",
        glow: "0 0 0 1px rgba(255,255,255,0.45), 0 20px 40px rgba(74, 21, 30, 0.12)"
      }
    }
  },
  plugins: []
};
