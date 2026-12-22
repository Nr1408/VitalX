/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: 'rgb(var(--vx-obsidian) / <alpha-value>)',
        surface: 'rgb(var(--vx-surface) / <alpha-value>)',
        surfaceElevated: 'rgb(var(--vx-surface-elevated) / <alpha-value>)',
        borderSubtle: 'rgb(var(--vx-border) / <alpha-value>)',
        pulse: 'rgb(var(--vx-pulse) / <alpha-value>)',
        cyanGlow: 'rgb(var(--vx-cyan) / <alpha-value>)',
        amberWarn: 'rgb(var(--vx-amber) / <alpha-value>)',
        roseAlert: 'rgb(var(--vx-rose) / <alpha-value>)',
        violetLift: 'rgb(var(--vx-violet) / <alpha-value>)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
