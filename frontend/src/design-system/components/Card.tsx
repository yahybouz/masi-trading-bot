import React from 'react'
import { clsx } from 'clsx'

// ============================================================
// TYPES
// ============================================================

export type CardVariant = 'default' | 'elevated' | 'bordered' | 'buy' | 'sell' | 'neutral'
export type CardPadding = 'none' | 'sm' | 'md' | 'lg'

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant
  padding?: CardPadding
  hoverable?: boolean
  children: React.ReactNode
}

export interface CardHeaderProps extends React.HTMLAttributes<HTMLDivElement> {
  title?: string
  subtitle?: string
  rightContent?: React.ReactNode
  icon?: React.ReactNode
}

export interface CardBodyProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode
}

export interface CardFooterProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode
}

// ============================================================
// STYLES
// ============================================================

const variantStyles: Record<CardVariant, string> = {
  default: 'bg-trading-bg-card border border-trading-border',
  elevated: 'bg-trading-bg-elevated border border-trading-border-bright shadow-card',
  bordered: 'bg-trading-bg-card border-2 border-trading-border-bright',
  buy: 'bg-buy/5 border border-buy/25 shadow-buy',
  sell: 'bg-sell/5 border border-sell/25 shadow-sell',
  neutral: 'bg-neutral/5 border border-neutral/25 shadow-neutral',
}

const paddingStyles: Record<CardPadding, string> = {
  none: '',
  sm: 'p-3',
  md: 'p-4',
  lg: 'p-6',
}

// ============================================================
// CARD COMPONENT
// ============================================================

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ variant = 'default', padding = 'md', hoverable = false, className, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={clsx(
          'rounded-xl transition-all duration-200 animate-fade-in',
          variantStyles[variant],
          paddingStyles[padding],
          hoverable && 'cursor-pointer hover:shadow-card-hover hover:border-trading-border-bright hover:-translate-y-0.5',
          className,
        )}
        {...props}
      >
        {children}
      </div>
    )
  },
)

Card.displayName = 'Card'

// ============================================================
// CARD HEADER
// ============================================================

export const CardHeader = React.forwardRef<HTMLDivElement, CardHeaderProps>(
  ({ title, subtitle, rightContent, icon, className, children, ...props }, ref) => {
    if (children) {
      return (
        <div ref={ref} className={clsx('mb-4', className)} {...props}>
          {children}
        </div>
      )
    }

    return (
      <div
        ref={ref}
        className={clsx('flex items-start justify-between mb-4', className)}
        {...props}
      >
        <div className="flex items-center gap-3 min-w-0">
          {icon && (
            <div className="shrink-0 w-8 h-8 rounded-lg bg-trading-bg-elevated flex items-center justify-center text-text-secondary">
              {icon}
            </div>
          )}
          <div className="min-w-0">
            {title && (
              <h3 className="text-heading font-semibold text-text-primary truncate">{title}</h3>
            )}
            {subtitle && (
              <p className="text-xs text-text-muted mt-0.5 truncate">{subtitle}</p>
            )}
          </div>
        </div>
        {rightContent && (
          <div className="shrink-0 ml-4">{rightContent}</div>
        )}
      </div>
    )
  },
)

CardHeader.displayName = 'CardHeader'

// ============================================================
// CARD BODY
// ============================================================

export const CardBody = React.forwardRef<HTMLDivElement, CardBodyProps>(
  ({ className, children, ...props }, ref) => {
    return (
      <div ref={ref} className={clsx('', className)} {...props}>
        {children}
      </div>
    )
  },
)

CardBody.displayName = 'CardBody'

// ============================================================
// CARD FOOTER
// ============================================================

export const CardFooter = React.forwardRef<HTMLDivElement, CardFooterProps>(
  ({ className, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={clsx('mt-4 pt-4 border-t border-trading-border', className)}
        {...props}
      >
        {children}
      </div>
    )
  },
)

CardFooter.displayName = 'CardFooter'

// ============================================================
// STAT CARD (convenience component)
// ============================================================

export interface StatCardProps {
  label: string
  value: string | number
  change?: number
  changeLabel?: string
  icon?: React.ReactNode
  variant?: CardVariant
  className?: string
}

export function StatCard({
  label,
  value,
  change,
  changeLabel,
  icon,
  variant = 'default',
  className,
}: StatCardProps) {
  const isPositive = change !== undefined && change > 0
  const isNegative = change !== undefined && change < 0

  return (
    <Card variant={variant} className={className}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs text-text-muted uppercase tracking-wider mb-1">{label}</p>
          <p className="font-mono text-2xl font-bold text-text-primary">{value}</p>
          {change !== undefined && (
            <p
              className={clsx(
                'text-xs mt-1 font-medium',
                isPositive && 'text-buy',
                isNegative && 'text-sell',
                !isPositive && !isNegative && 'text-text-muted',
              )}
            >
              {isPositive && '+'}
              {change}%{changeLabel && ` ${changeLabel}`}
            </p>
          )}
        </div>
        {icon && (
          <div className="text-text-muted opacity-60">{icon}</div>
        )}
      </div>
    </Card>
  )
}
