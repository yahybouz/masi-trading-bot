import React from 'react'
import { clsx } from 'clsx'

// ============================================================
// TYPES
// ============================================================

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'
export type ButtonSize = 'xs' | 'sm' | 'md' | 'lg'

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  isLoading?: boolean
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
  fullWidth?: boolean
}

// ============================================================
// VARIANT STYLES
// ============================================================

const variantStyles: Record<ButtonVariant, string> = {
  primary: clsx(
    'bg-neutral text-white border border-neutral/50',
    'hover:bg-neutral/90 hover:shadow-neutral',
    'active:bg-neutral/80',
    'focus-visible:ring-2 focus-visible:ring-neutral/50',
  ),
  secondary: clsx(
    'bg-trading-bg-elevated text-text-primary border border-trading-border',
    'hover:bg-trading-bg-card hover:border-trading-border-bright',
    'active:bg-trading-bg',
    'focus-visible:ring-2 focus-visible:ring-neutral/30',
  ),
  ghost: clsx(
    'bg-transparent text-text-secondary border border-transparent',
    'hover:bg-trading-bg-elevated hover:text-text-primary',
    'active:bg-trading-bg-card',
    'focus-visible:ring-2 focus-visible:ring-neutral/30',
  ),
  danger: clsx(
    'bg-sell/10 text-sell border border-sell/25',
    'hover:bg-sell/20 hover:shadow-sell',
    'active:bg-sell/30',
    'focus-visible:ring-2 focus-visible:ring-sell/30',
  ),
  success: clsx(
    'bg-buy/10 text-buy border border-buy/25',
    'hover:bg-buy/20 hover:shadow-buy',
    'active:bg-buy/30',
    'focus-visible:ring-2 focus-visible:ring-buy/30',
  ),
}

const sizeStyles: Record<ButtonSize, string> = {
  xs: 'h-6 px-2 text-xs gap-1 rounded',
  sm: 'h-8 px-3 text-sm gap-1.5 rounded',
  md: 'h-9 px-4 text-sm gap-2 rounded-lg',
  lg: 'h-11 px-6 text-base gap-2 rounded-lg',
}

// ============================================================
// COMPONENT
// ============================================================

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = 'secondary',
      size = 'md',
      isLoading = false,
      leftIcon,
      rightIcon,
      fullWidth = false,
      className,
      children,
      disabled,
      ...props
    },
    ref,
  ) => {
    const isDisabled = disabled || isLoading

    return (
      <button
        ref={ref}
        disabled={isDisabled}
        className={clsx(
          // Base styles
          'inline-flex items-center justify-center font-medium',
          'transition-all duration-200 outline-none',
          'focus-visible:outline-none',
          // Variant
          variantStyles[variant],
          // Size
          sizeStyles[size],
          // Full width
          fullWidth && 'w-full',
          // Disabled
          isDisabled && 'opacity-50 cursor-not-allowed pointer-events-none',
          className,
        )}
        {...props}
      >
        {isLoading ? (
          <LoadingSpinner size={size} />
        ) : (
          leftIcon && <span className="shrink-0">{leftIcon}</span>
        )}
        {children && <span>{children}</span>}
        {!isLoading && rightIcon && <span className="shrink-0">{rightIcon}</span>}
      </button>
    )
  },
)

Button.displayName = 'Button'

// ============================================================
// LOADING SPINNER
// ============================================================

function LoadingSpinner({ size }: { size: ButtonSize }) {
  const spinnerSize = {
    xs: 'w-3 h-3',
    sm: 'w-3.5 h-3.5',
    md: 'w-4 h-4',
    lg: 'w-5 h-5',
  }[size]

  return (
    <svg
      className={clsx('animate-spin text-current', spinnerSize)}
      xmlns="http://www.w3.org/2000/svg"
      fill="none"
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="4"
      />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
      />
    </svg>
  )
}
