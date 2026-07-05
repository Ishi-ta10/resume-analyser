/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Analytical instrument palette (dark)
        canvas: '#0F1418', // deep desaturated ink base
        surface: '#191F27', // panels
        surface2: '#212934', // raised panels / inputs
        line: '#2A323C', // hairline borders
        signal: {
          DEFAULT: '#E6A537', // calibrated amber accent (fit score / primary)
          soft: '#2A2213',
          hi: '#F2BE5C',
        },
        matched: {
          DEFAULT: '#3FA694', // deep teal — "present"
          soft: '#132A27',
        },
        gap: {
          DEFAULT: '#C76B7E', // muted rose-clay — "absent"
          soft: '#2B1A20',
        },
        ink: {
          DEFAULT: '#E7ECF2', // primary text
          muted: '#93A0AE', // secondary text
          faint: '#5C6773', // tertiary / axis labels
        },
        // "Paper" for the report/certificate moment
        paper: '#F5F2EA',
        'paper-ink': '#1B2027',
        'paper-line': '#DED8C9',
      },
      fontFamily: {
        display: ['Space Grotesk', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['IBM Plex Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        panel: '0 1px 0 0 rgb(255 255 255 / 0.02) inset, 0 10px 30px -18px rgb(0 0 0 / 0.7)',
        paper: '0 24px 70px -24px rgb(0 0 0 / 0.6)',
      },
      keyframes: {
        'fade-in': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'rise-in': {
          '0%': { opacity: '0', transform: 'translateY(12px) scale(0.98)' },
          '100%': { opacity: '1', transform: 'translateY(0) scale(1)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 0.45s ease-out both',
        'rise-in': 'rise-in 0.5s cubic-bezier(0.22, 1, 0.36, 1) both',
      },
    },
  },
  plugins: [],
}
