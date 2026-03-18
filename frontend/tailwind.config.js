/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // MASI Trading Dark Theme
        trading: {
          bg: '#0a0e1a',
          'bg-secondary': '#0f1629',
          'bg-card': '#141b2d',
          'bg-elevated': '#1a2340',
          border: '#1e2d4a',
          'border-bright': '#2a3f6b',
        },
        // Signal colors
        buy: {
          DEFAULT: '#00ff88',
          dim: '#00cc6a',
          glow: 'rgba(0, 255, 136, 0.15)',
          bg: 'rgba(0, 255, 136, 0.08)',
        },
        sell: {
          DEFAULT: '#ff4466',
          dim: '#cc3352',
          glow: 'rgba(255, 68, 102, 0.15)',
          bg: 'rgba(255, 68, 102, 0.08)',
        },
        neutral: {
          DEFAULT: '#0088ff',
          dim: '#0066cc',
          glow: 'rgba(0, 136, 255, 0.15)',
          bg: 'rgba(0, 136, 255, 0.08)',
        },
        hold: {
          DEFAULT: '#6b7280',
          dim: '#4b5563',
          bg: 'rgba(107, 114, 128, 0.08)',
        },
        // Text
        text: {
          primary: '#e2e8f0',
          secondary: '#94a3b8',
          muted: '#475569',
          accent: '#00ff88',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      fontSize: {
        'display-lg': ['3rem', { lineHeight: '1.1', fontWeight: '700' }],
        'display': ['2.25rem', { lineHeight: '1.2', fontWeight: '700' }],
        'heading-xl': ['1.5rem', { lineHeight: '1.3', fontWeight: '600' }],
        'heading-lg': ['1.25rem', { lineHeight: '1.4', fontWeight: '600' }],
        'heading': ['1.125rem', { lineHeight: '1.5', fontWeight: '600' }],
      },
      boxShadow: {
        'card': '0 4px 24px rgba(0, 0, 0, 0.4)',
        'card-hover': '0 8px 32px rgba(0, 0, 0, 0.6)',
        'buy': '0 0 20px rgba(0, 255, 136, 0.2)',
        'sell': '0 0 20px rgba(255, 68, 102, 0.2)',
        'neutral': '0 0 20px rgba(0, 136, 255, 0.2)',
        'glow-buy': '0 0 40px rgba(0, 255, 136, 0.15)',
        'glow-sell': '0 0 40px rgba(255, 68, 102, 0.15)',
      },
      animation: {
        'pulse-buy': 'pulse-buy 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'pulse-sell': 'pulse-sell 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'ticker': 'ticker 20s linear infinite',
        'fade-in': 'fadeIn 0.3s ease-out',
        'slide-up': 'slideUp 0.4s ease-out',
      },
      keyframes: {
        'pulse-buy': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '.4', boxShadow: '0 0 30px rgba(0, 255, 136, 0.4)' },
        },
        'pulse-sell': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '.4', boxShadow: '0 0 30px rgba(255, 68, 102, 0.4)' },
        },
        'ticker': {
          '0%': { transform: 'translateX(100%)' },
          '100%': { transform: 'translateX(-100%)' },
        },
        'fadeIn': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'slideUp': {
          '0%': { opacity: '0', transform: 'translateY(16px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      backdropBlur: {
        'xs': '2px',
      },
    },
  },
  plugins: [],
}
