/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    screens: {
      sm: '640px',
      md: '900px',
      lg: '1200px',
      xl: '1440px',
    },
    extend: {
      colors: {
        bg: 'var(--color-bg)',
        surface: 'var(--color-surface)',
        'surface-warm': 'var(--color-surface-warm)',
        ink: 'var(--color-ink)',
        muted: 'var(--color-muted)',
        accent: 'var(--color-accent)',
        highlight: 'var(--color-highlight)',
        success: 'var(--color-success)',
        warning: 'var(--color-warning)',
        danger: 'var(--color-danger)',
      },
      fontFamily: {
        display: ['"Inter Tight"', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        card: '16px',
        panel: '20px',
        pill: '999px',
      },
      boxShadow: {
        'nb-sm': '3px 3px 0px var(--color-ink)',
        'nb-md': '5px 5px 0px var(--color-ink)',
        'nb-lg': '7px 7px 0px var(--color-ink)',
      },
    },
  },
  plugins: [],
};
