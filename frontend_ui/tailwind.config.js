/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: '#0b2a3c', soft: '#3d5a6c', mute: '#6b8797' },
        glacier: {
          50: '#f1f8fb', 100: '#e3f1f6', 200: '#c7e3ee', 300: '#9fd0e2', 400: '#5fb3d0',
          500: '#2b94b8', 600: '#0e7490', 700: '#0c5d75', 800: '#0b4a5e', 900: '#0b3a4b',
        },
        danger: '#b4372f',
        warn: '#b7791f',
        ok: '#0f766e',
      },
      boxShadow: {
        glass: '0 10px 40px -14px rgba(14, 116, 144, 0.28), inset 0 1px 0 rgba(255,255,255,0.7)',
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'system-ui', '-apple-system', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        mono: ['JetBrains Mono', 'Cascadia Mono', 'Consolas', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
