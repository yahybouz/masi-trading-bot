import React from 'react'
import { clsx } from 'clsx'
import type { SignalType } from '../tokens'
import { signalConfig } from '../tokens'

// ============================================================
// TYPES
// ============================================================

export type SignalBadgeSize = 'sm' | 'md' | 'lg' | 'xl'
export type SignalBadgeVariant = 'filled' | 'outlined' | 'pill' | 'icon-only'

export interface SignalBadgeProps {
  signal: SignalType
  size?: SignalBadgeSize
  variant?: SignalBadgeVariant
  confidence?: number  // 0–100 confidence score
  animated?: boolean
  className?: string
}

// ============================================================
// SIGNAL-SPECIFIC STYLES
// ============================================================

const signalStyles: Record<
  SignalType,
  { filled: string; outlined: string; glow: string; icon: string }
> = {
  BUY: {
    filled: 'bg-buy text-trading-bg font-bold',
    outlined: 'bg-buy/10 text-buy border border-buy/30',
    glow: 'shadow-buy',
    icon: '↑',
  },
  SELL: {
    filled: 'bg-sell text-white font-bold',
    outlined: 'bg-sell/10 text-sell border border-sell/30',
    glow: 'shadow-sell',
    icon: '↓',
  },
  HOLD: {
    filled: 'bg-hold text-white font-bold',
    outlined: 'bg-hold/10 text-hold border border-hold/20',
    glow: '',
    icon: '→',
  },
}

const sizeStyles: Record<SignalBadgeSize, { badge: string; text: string; icon: string; dot: string }> = {
  sm: {
    badge: 'h-5 px-1.5 gap-1 rounded text-[10px]',
    text: 'text-[10px] tracking-wider',
    icon: 'text-xs',
    dot: 'w-1.5 h-1.5',
  },
  md: {
    badge: 'h-6 px-2 gap-1 rounded text-xs',
    text: 'text-xs tracking-wider',
    icon: 'text-sm',
    dot: 'w-2 h-2',
  },
  lg: {
    badge: 'h-8 px-3 gap-1.5 rounded-lg text-sm',
    text: 'text-sm tracking-wide',
    icon: 'text-base',
    dot: 'w-2 h-2',
  },
  xl: {
    badge: 'h-10 px-4 gap-2 rounded-xl text-base',
    text: 'text-base tracking-wide',
    icon: 'text-lg',
    dot: 'w-2.5 h-2.5',
  },
}

// ============================================================
// COMPONENT
// ============================================================

export function SignalBadge({
  signal,
  size = 'md',
  variant = 'outlined',
  confidence,
  animated = false,
  className,
}: SignalBadgeProps) {
  const styles = signalStyles[signal]
  const sizes = sizeStyles[size]
  const config = signalConfig[signal]

  const baseStyles = clsx(
    'inline-flex items-center font-mono font-semibold uppercase',
    'transition-all duration-200 select-none',
    sizes.badge,
    variant === 'filled' ? styles.filled : styles.outlined,
    animated && signal === 'BUY' && 'animate-pulse-buy',
    animated && signal === 'SELL' && 'animate-pulse-sell',
    styles.glow,
    className,
  )

  if (variant === 'icon-only') {
    return (
      <span
        className={clsx(
          'inline-flex items-center justify-center w-7 h-7 rounded-lg',
          'text-lg font-bold',
          styles.outlined,
          styles.glow,
          animated && signal === 'BUY' && 'animate-pulse-buy',
          animated && signal === 'SELL' && 'animate-pulse-sell',
          className,
        )}
        title={signal}
      >
        {styles.icon}
      </span>
    )
  }

  if (variant === 'pill') {
    return (
      <span
        className={clsx(
          'inline-flex items-center gap-1.5 rounded-full',
          sizes.badge,
          styles.outlined,
          styles.glow,
          className,
        )}
      >
        <span className={clsx('rounded-full shrink-0', sizes.dot, config.textClass, 'bg-current')} />
        <span className={clsx('font-mono font-semibold uppercase', sizes.text)}>
          {signal}
        </span>
        {confidence !== undefined && (
          <span className="text-text-muted text-[10px] font-sans font-normal">
            {confidence}%
          </span>
        )}
      </span>
    )
  }

  return (
    <span className={baseStyles}>
      <span className={sizes.icon} aria-hidden="true">
        {styles.icon}
      </span>
      <span className={sizes.text}>{signal}</span>
      {confidence !== undefined && (
        <span className="text-[10px] font-sans font-normal opacity-70 ml-0.5">
          {confidence}%
        </span>
      )}
    </span>
  )
}

// ============================================================
// SIGNAL INDICATOR (minimal dot + label)
// ============================================================

export interface SignalIndicatorProps {
  signal: SignalType
  label?: string
  className?: string
}

export function SignalIndicator({ signal, label, className }: SignalIndicatorProps) {
  const dotColor = {
    BUY: 'bg-buy',
    SELL: 'bg-sell',
    HOLD: 'bg-hold',
  }[signal]

  const textColor = {
    BUY: 'text-buy',
    SELL: 'text-sell',
    HOLD: 'text-hold',
  }[signal]

  return (
    <span className={clsx('inline-flex items-center gap-2', className)}>
      <span className={clsx('w-2 h-2 rounded-full', dotColor)} />
      <span className={clsx('text-sm font-mono font-semibold', textColor)}>
        {label ?? signal}
      </span>
    </span>
  )
}

// ============================================================
// CONFIDENCE BAR
// ============================================================

export interface ConfidenceBarProps {
  confidence: number  // 0–100
  signal: SignalType
  showLabel?: boolean
  className?: string
}

export function ConfidenceBar({
  confidence,
  signal,
  showLabel = true,
  className,
}: ConfidenceBarProps) {
  const barColor = {
    BUY: 'bg-buy',
    SELL: 'bg-sell',
    HOLD: 'bg-hold',
  }[signal]

  const level = confidence >= 80 ? 'HIGH' : confidence >= 60 ? 'MED' : 'LOW'
  const levelColor = confidence >= 80
    ? 'text-buy'
    : confidence >= 60
    ? 'text-amber-400'
    : 'text-sell'

  return (
    <div className={clsx('space-y-1', className)}>
      {showLabel && (
        <div className="flex items-center justify-between text-xs">
          <span className="text-text-muted">Confidence</span>
          <span className={clsx('font-mono font-semibold', levelColor)}>
            {confidence}% <span className="text-[10px]">({level})</span>
          </span>
        </div>
      )}
      <div className="h-1.5 bg-trading-bg-elevated rounded-full overflow-hidden">
        <div
          className={clsx('h-full rounded-full transition-all duration-700', barColor)}
          style={{ width: `${Math.min(100, Math.max(0, confidence))}%` }}
        />
      </div>
    </div>
  )
}
