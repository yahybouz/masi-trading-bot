import React from 'react'
import { clsx } from 'clsx'

// ============================================================
// TYPES
// ============================================================

export type BadgeVariant =
  | 'default'
  | 'secondary'
  | 'success'
  | 'warning'
  | 'danger'
  | 'info'
  | 'buy'
  | 'sell'
  | 'hold'

export type BadgeSize = 'xs' | 'sm' | 'md'

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant
  size?: BadgeSize
  dot?: boolean
  pulse?: boolean
  icon?: React.ReactNode
}

// ============================================================
// STYLES
// ============================================================

const variantStyles: Record<BadgeVariant, string> = {
  default: 'bg-trading-bg-elevated text-text-secondary border border-trading-border',
  secondary: 'bg-trading-bg-card text-text-muted border border-trading-border',
  success: 'bg-buy/10 text-buy border border-buy/25',
  warning: 'bg-amber-400/10 text-amber-400 border border-amber-400/25',
  danger: 'bg-sell/10 text-sell border border-sell/25',
  info: 'bg-neutral/10 text-neutral border border-neutral/25',
  buy: 'bg-buy/10 text-buy border border-buy/25',
  sell: 'bg-sell/10 text-sell border border-sell/25',
  hold: 'bg-hold/10 text-hold border border-hold/20',
}

const dotVariantStyles: Record<BadgeVariant, string> = {
  default: 'bg-text-muted',
  secondary: 'bg-text-muted',
  success: 'bg-buy',
  warning: 'bg-amber-400',
  danger: 'bg-sell',
  info: 'bg-neutral',
  buy: 'bg-buy',
  sell: 'bg-sell',
  hold: 'bg-hold',
}

const pulseVariantStyles: Record<BadgeVariant, string> = {
  default: '',
  secondary: '',
  success: 'animate-pulse-buy',
  warning: '',
  danger: 'animate-pulse-sell',
  info: '',
  buy: 'animate-pulse-buy',
  sell: 'animate-pulse-sell',
  hold: '',
}

const sizeStyles: Record<BadgeSize, string> = {
  xs: 'text-[10px] px-1.5 py-0.5 gap-1',
  sm: 'text-xs px-2 py-0.5 gap-1',
  md: 'text-xs px-2.5 py-1 gap-1.5',
}

const dotSizeStyles: Record<BadgeSize, string> = {
  xs: 'w-1.5 h-1.5',
  sm: 'w-2 h-2',
  md: 'w-2 h-2',
}

// ============================================================
// COMPONENT
// ============================================================

export const Badge = React.forwardRef<HTMLSpanElement, BadgeProps>(
  (
    {
      variant = 'default',
      size = 'sm',
      dot = false,
      pulse = false,
      icon,
      className,
      children,
      ...props
    },
    ref,
  ) => {
    return (
      <span
        ref={ref}
        className={clsx(
          'inline-flex items-center font-medium rounded-full',
          variantStyles[variant],
          sizeStyles[size],
          className,
        )}
        {...props}
      >
        {dot && (
          <span
            className={clsx(
              'rounded-full shrink-0',
              dotSizeStyles[size],
              dotVariantStyles[variant],
              pulse && pulseVariantStyles[variant],
            )}
          />
        )}
        {icon && <span className="shrink-0">{icon}</span>}
        {children}
      </span>
    )
  },
)

Badge.displayName = 'Badge'

// ============================================================
// STATUS BADGE (live data indicator)
// ============================================================

export interface StatusBadgeProps {
  status: 'live' | 'offline' | 'loading' | 'error'
  label?: string
  size?: BadgeSize
}

const statusConfig: Record<
  StatusBadgeProps['status'],
  { variant: BadgeVariant; label: string; pulse: boolean }
> = {
  live: { variant: 'success', label: 'LIVE', pulse: true },
  offline: { variant: 'secondary', label: 'OFFLINE', pulse: false },
  loading: { variant: 'warning', label: 'LOADING', pulse: true },
  error: { variant: 'danger', label: 'ERROR', pulse: false },
}

export function StatusBadge({ status, label, size = 'sm' }: StatusBadgeProps) {
  const config = statusConfig[status]
  return (
    <Badge variant={config.variant} size={size} dot pulse={config.pulse}>
      {label ?? config.label}
    </Badge>
  )
}
