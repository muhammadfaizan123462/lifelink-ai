/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Single brand accent: clinical crimson. Blood donation is the
        // product's identity, so the accent is red; everything else is a
        // neutral gray. No second accent colour (the old teal override was
        // removed). Existing brand-500/600/700 values are unchanged.
        // White on brand-600 (#b91c1c) is 5.9:1 — passes WCAG AA.
        brand: {
          50: '#fef2f2',
          100: '#fee2e2',
          200: '#fecaca',
          300: '#fca5a5',
          400: '#f87171',
          500: '#dc2626',
          600: '#b91c1c',
          700: '#991b1b',
          800: '#7f1d1d',
          900: '#450a0a',
        },
      },
    },
  },
  plugins: [],
}
