/**
 * MASI Trading Bot - Design System Tokens
 * Dark trading theme with strong visual hierarchy
 */

// ============================================================
// COLOR PALETTE
// ============================================================

export const colors = {
  // Background layers (from darkest to elevated)
  background: {
    base: '#0a0e1a',        // App background — very dark navy
    secondary: '#0f1629',   // Panels, sidebars
    card: '#141b2d',        // Cards, modals
    elevated: '#1a2340',    // Dropdowns, tooltips
    overlay: 'rgba(10, 14, 26, 0.85)', // Semi-transparent overlay
  },

  // Border colors
  border: {
    subtle: '#1e2d4a',      // Default card border
    default: '#2a3f6b',     // Active/focus borders
    bright: '#3a5490',      // Highlighted borders
  },

  // Signal colors — core to trading UX
  signal: {
    buy: {
      DEFAULT: '#00ff88',
      dim: '#00cc6a',
      dark: '#00994f',
      glow: 'rgba(0, 255, 136, 0.15)',
      bg: 'rgba(0, 255, 136, 0.08)',
      border: 'rgba(0, 255, 136, 0.25)',
    },
    sell: {
      DEFAULT: '#ff4466',
      dim: '#cc3352',
      dark: '#991f3e',
      glow: 'rgba(255, 68, 102, 0.15)',
      bg: 'rgba(255, 68, 102, 0.08)',
      border: 'rgba(255, 68, 102, 0.25)',
    },
    hold: {
      DEFAULT: '#6b7280',
      dim: '#4b5563',
      dark: '#374151',
      glow: 'rgba(107, 114, 128, 0.10)',
      bg: 'rgba(107, 114, 128, 0.08)',
      border: 'rgba(107, 114, 128, 0.20)',
    },
    neutral: {
      DEFAULT: '#0088ff',
      dim: '#0066cc',
      dark: '#004499',
      glow: 'rgba(0, 136, 255, 0.15)',
      bg: 'rgba(0, 136, 255, 0.08)',
      border: 'rgba(0, 136, 255, 0.25)',
    },
  },

  // Text hierarchy
  text: {
    primary: '#e2e8f0',     // Main readable text
    secondary: '#94a3b8',   // Secondary labels, descriptions
    muted: '#475569',       // Disabled, placeholders
    inverse: '#0a0e1a',     // Text on bright backgrounds
    accent: '#00ff88',      // Highlights, active links
  },

  // System colors
  system: {
    success: '#00ff88',
    warning: '#ffaa00',
    error: '#ff4466',
    info: '#0088ff',
  },
} as const

// ============================================================
// TYPOGRAPHY
// ============================================================

export const typography = {
  family: {
    sans: "'Inter', system-ui, -apple-system, sans-serif",
    mono: "'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace",
  },

  size: {
    xs: '0.75rem',      // 12px
    sm: '0.875rem',     // 14px
    base: '1rem',       // 16px
    lg: '1.125rem',     // 18px
    xl: '1.25rem',      // 20px
    '2xl': '1.5rem',    // 24px
    '3xl': '1.875rem',  // 30px
    '4xl': '2.25rem',   // 36px
    '5xl': '3rem',      // 48px
  },

  weight: {
    normal: 400,
    medium: 500,
    semibold: 600,
    bold: 700,
  },

  lineHeight: {
    tight: 1.1,
    snug: 1.25,
    normal: 1.5,
    relaxed: 1.625,
  },

  // Semantic text styles
  styles: {
    displayLg: { fontSize: '3rem', fontWeight: 700, lineHeight: 1.1 },
    display: { fontSize: '2.25rem', fontWeight: 700, lineHeight: 1.2 },
    headingXl: { fontSize: '1.5rem', fontWeight: 600, lineHeight: 1.3 },
    headingLg: { fontSize: '1.25rem', fontWeight: 600, lineHeight: 1.4 },
    heading: { fontSize: '1.125rem', fontWeight: 600, lineHeight: 1.5 },
    body: { fontSize: '1rem', fontWeight: 400, lineHeight: 1.5 },
    bodySmall: { fontSize: '0.875rem', fontWeight: 400, lineHeight: 1.5 },
    caption: { fontSize: '0.75rem', fontWeight: 400, lineHeight: 1.5 },
    // Monospace for trading numbers
    price: { fontSize: '1.5rem', fontWeight: 600, fontFamily: "'JetBrains Mono', monospace" },
    priceLg: { fontSize: '2rem', fontWeight: 700, fontFamily: "'JetBrains Mono', monospace" },
    ticker: { fontSize: '0.875rem', fontWeight: 500, fontFamily: "'JetBrains Mono', monospace" },
  },
} as const

// ============================================================
// SPACING
// ============================================================

export const spacing = {
  0: '0',
  px: '1px',
  0.5: '0.125rem',   // 2px
  1: '0.25rem',      // 4px
  1.5: '0.375rem',   // 6px
  2: '0.5rem',       // 8px
  2.5: '0.625rem',   // 10px
  3: '0.75rem',      // 12px
  4: '1rem',         // 16px
  5: '1.25rem',      // 20px
  6: '1.5rem',       // 24px
  8: '2rem',         // 32px
  10: '2.5rem',      // 40px
  12: '3rem',        // 48px
  16: '4rem',        // 64px
  20: '5rem',        // 80px
} as const

// ============================================================
// BORDER RADIUS
// ============================================================

export const radius = {
  none: '0',
  sm: '0.25rem',     // 4px
  DEFAULT: '0.5rem', // 8px
  md: '0.5rem',
  lg: '0.75rem',     // 12px
  xl: '1rem',        // 16px
  '2xl': '1.5rem',   // 24px
  full: '9999px',
} as const

// ============================================================
// SHADOWS
// ============================================================

export const shadows = {
  card: '0 4px 24px rgba(0, 0, 0, 0.4)',
  cardHover: '0 8px 32px rgba(0, 0, 0, 0.6)',
  buy: '0 0 20px rgba(0, 255, 136, 0.2)',
  sell: '0 0 20px rgba(255, 68, 102, 0.2)',
  neutral: '0 0 20px rgba(0, 136, 255, 0.2)',
  glowBuy: '0 0 40px rgba(0, 255, 136, 0.15)',
  glowSell: '0 0 40px rgba(255, 68, 102, 0.15)',
} as const

// ============================================================
// TRANSITIONS
// ============================================================

export const transitions = {
  fast: 'all 0.15s ease',
  default: 'all 0.2s ease',
  slow: 'all 0.3s ease',
  spring: 'all 0.4s cubic-bezier(0.34, 1.56, 0.64, 1)',
} as const

// ============================================================
// BREAKPOINTS
// ============================================================

export const breakpoints = {
  sm: '640px',
  md: '768px',
  lg: '1024px',
  xl: '1280px',
  '2xl': '1536px',
} as const

// ============================================================
// Z-INDEX
// ============================================================

export const zIndex = {
  base: 0,
  raised: 10,
  dropdown: 100,
  sticky: 200,
  overlay: 300,
  modal: 400,
  toast: 500,
} as const

// ============================================================
// SIGNAL TYPES
// ============================================================

export type SignalType = 'BUY' | 'SELL' | 'HOLD'
export type TrendDirection = 'up' | 'down' | 'flat'

export const signalConfig = {
  BUY: {
    label: 'BUY',
    color: colors.signal.buy.DEFAULT,
    bg: colors.signal.buy.bg,
    border: colors.signal.buy.border,
    glow: colors.signal.buy.glow,
    textClass: 'text-buy',
    bgClass: 'bg-buy/10',
    borderClass: 'border-buy/25',
    glowClass: 'shadow-buy',
  },
  SELL: {
    label: 'SELL',
    color: colors.signal.sell.DEFAULT,
    bg: colors.signal.sell.bg,
    border: colors.signal.sell.border,
    glow: colors.signal.sell.glow,
    textClass: 'text-sell',
    bgClass: 'bg-sell/10',
    borderClass: 'border-sell/25',
    glowClass: 'shadow-sell',
  },
  HOLD: {
    label: 'HOLD',
    color: colors.signal.hold.DEFAULT,
    bg: colors.signal.hold.bg,
    border: colors.signal.hold.border,
    glow: colors.signal.hold.glow,
    textClass: 'text-hold',
    bgClass: 'bg-hold/10',
    borderClass: 'border-hold/25',
    glowClass: '',
  },
} as const
