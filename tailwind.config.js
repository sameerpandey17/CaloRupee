/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./frontend/**/*.html",
    "./frontend/js/**/*.js",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        "tertiary-fixed": "#fdc825",
        "tertiary-container": "#fdc825",
        "inverse-primary": "#86f898",
        "outline": "#72796d",
        "primary-container": "#86f898",
        "background": "#f2f9ea",
        "surface-bright": "#f2f9ea",
        "on-secondary": "#ffefeb",
        "on-background": "#2a3127",
        "on-primary-fixed-variant": "#00682a",
        "secondary-dim": "#65493f",
        "on-tertiary-container": "#584300",
        "outline-variant": "#a8afa2",
        "primary-fixed": "#86f898",
        "on-tertiary-fixed-variant": "#634c00",
        "inverse-surface": "#0a1008",
        "on-secondary-fixed-variant": "#6a4e44",
        "on-primary": "#cfffcf",
        "on-surface": "#2a3127",
        "secondary-container": "#f6cfc2",
        "on-primary-fixed": "#00481b",
        "on-surface-variant": "#575e52",
        "secondary-fixed": "#f6cfc2",
        "on-primary-container": "#005d25",
        "surface-variant": "#d6e0cd",
        "surface-container": "#e2ebda",
        "on-error-container": "#520c00",
        "inverse-on-surface": "#989f92",
        "error-container": "#f95630",
        "tertiary-fixed-dim": "#edba10",
        "surface-container-high": "#dce6d4",
        "tertiary-dim": "#644c00",
        "on-error": "#ffefec",
        "on-tertiary": "#fff1d8",
        "primary-fixed-dim": "#78e98b",
        "primary": "#006a2b",
        "on-secondary-fixed": "#4b3229",
        "surface-dim": "#ccd8c4",
        "surface-container-low": "#ebf3e3",
        "primary-dim": "#005d24",
        "surface": "#f2f9ea",
        "error-dim": "#b92902",
        "secondary": "#72554b",
        "surface-tint": "#006a2b",
        "surface-container-lowest": "#ffffff",
        "secondary-fixed-dim": "#e7c1b4",
        "on-secondary-container": "#5f453b",
        "on-tertiary-fixed": "#403000",
        "tertiary": "#725800",
        "surface-container-highest": "#d6e0cd",
        "error": "#b02500"
      },
      borderRadius: {
        DEFAULT: "1rem",
        lg: "2rem",
        xl: "3rem",
        full: "9999px"
      },
      fontFamily: {
        headline: ["Plus Jakarta Sans"],
        body: ["Be Vietnam Pro"],
        label: ["Plus Jakarta Sans"]
      }
    }
  },
  plugins: [
    require("@tailwindcss/forms"),
  ]
}
