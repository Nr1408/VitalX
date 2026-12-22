/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: '#06090f',
        surface: '#0d1320',
        surfaceElevated: '#131b2c',
        borderSubtle: '#1f2b42',
        pulse: '#22e58b',
        cyanGlow: '#38bdf8',
        amberWarn: '#f59e0b',
        roseAlert: '#fb7185',
        violetLift: '#a78bfa',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
