import React, { useState } from 'react'
import { clsx } from 'clsx'
import { Button } from '../design-system/components/Button'
import { Badge } from '../design-system/components/Badge'

// ============================================================
// TYPES
// ============================================================

export interface LoginCredentials {
  email: string
  password: string
  rememberMe: boolean
}

export interface LoginPageProps {
  onLogin?: (credentials: LoginCredentials) => Promise<void>
  onForgotPassword?: (email: string) => void
  isLoading?: boolean
  error?: string
}

export interface AuthState {
  token: string | null
  user: {
    id: string
    name: string
    email: string
    role: string
  } | null
}

// ============================================================
// TOKEN MANAGEMENT
// ============================================================

const TOKEN_KEY = 'masi_auth_token'

export const authStorage = {
  getToken: (): string | null => localStorage.getItem(TOKEN_KEY),
  setToken: (token: string): void => localStorage.setItem(TOKEN_KEY, token),
  removeToken: (): void => localStorage.removeItem(TOKEN_KEY),
  isAuthenticated: (): boolean => !!localStorage.getItem(TOKEN_KEY),
}

// ============================================================
// FORM INPUT
// ============================================================

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
  leftIcon?: React.ReactNode
  rightElement?: React.ReactNode
}

function Input({
  label,
  error,
  leftIcon,
  rightElement,
  className,
  id,
  ...props
}: InputProps) {
  const inputId = id ?? label.toLowerCase().replace(/\s+/g, '-')

  return (
    <div className="space-y-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-text-secondary block">
        {label}
      </label>
      <div className="relative">
        {leftIcon && (
          <div className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted pointer-events-none">
            {leftIcon}
          </div>
        )}
        <input
          id={inputId}
          className={clsx(
            'w-full h-10 bg-trading-bg-elevated border border-trading-border rounded-lg',
            'text-text-primary placeholder-text-muted text-sm',
            'transition-all duration-200 outline-none',
            'focus:border-neutral focus:ring-2 focus:ring-neutral/20',
            'hover:border-trading-border-bright',
            leftIcon ? 'pl-10 pr-4' : 'px-4',
            rightElement && 'pr-10',
            error && 'border-sell focus:border-sell focus:ring-sell/20',
            className,
          )}
          {...props}
        />
        {rightElement && (
          <div className="absolute right-3 top-1/2 -translate-y-1/2">
            {rightElement}
          </div>
        )}
      </div>
      {error && (
        <p className="text-sell text-xs flex items-center gap-1">
          <span>⚠</span> {error}
        </p>
      )}
    </div>
  )
}

// ============================================================
// LOGIN PAGE
// ============================================================

export function LoginPage({
  onLogin,
  onForgotPassword,
  isLoading: externalLoading = false,
  error: externalError,
}: LoginPageProps) {
  const [credentials, setCredentials] = useState<LoginCredentials>({
    email: '',
    password: '',
    rememberMe: false,
  })
  const [showPassword, setShowPassword] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | undefined>(externalError)
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<keyof LoginCredentials, string>>>({})

  const validate = (): boolean => {
    const errors: typeof fieldErrors = {}
    if (!credentials.email) {
      errors.email = 'Email requis'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(credentials.email)) {
      errors.email = 'Email invalide'
    }
    if (!credentials.password) {
      errors.password = 'Mot de passe requis'
    } else if (credentials.password.length < 6) {
      errors.password = '6 caractères minimum'
    }
    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(undefined)

    if (!validate()) return

    setIsLoading(true)
    try {
      await onLogin?.(credentials)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur de connexion')
    } finally {
      setIsLoading(false)
    }
  }

  const loading = isLoading || externalLoading

  return (
    <div className="min-h-screen bg-trading-bg flex items-center justify-center p-4">
      {/* Background decoration */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-buy/5 rounded-full blur-3xl" />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-neutral/5 rounded-full blur-3xl" />
        <div className="absolute top-3/4 left-1/2 w-64 h-64 bg-sell/3 rounded-full blur-3xl" />
      </div>

      <div className="relative w-full max-w-md animate-slide-up">
        {/* Logo / Brand */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-trading-bg-card border border-trading-border mb-4 shadow-card">
            <span className="text-3xl">📈</span>
          </div>
          <h1 className="text-2xl font-bold text-text-primary">
            MASI<span className="text-buy">Bot</span>
          </h1>
          <p className="text-text-muted text-sm mt-1">Trading algorithmique · Bourse de Casablanca</p>
          <div className="flex items-center justify-center gap-2 mt-2">
            <Badge variant="info" size="xs" dot>MASI Index</Badge>
            <Badge variant="success" size="xs" dot pulse>Marchés ouverts</Badge>
          </div>
        </div>

        {/* Card */}
        <div className="bg-trading-bg-card border border-trading-border rounded-2xl p-8 shadow-card">
          <div className="mb-6">
            <h2 className="text-heading-lg font-semibold text-text-primary">Connexion</h2>
            <p className="text-text-muted text-sm mt-1">
              Accédez à votre tableau de bord de trading
            </p>
          </div>

          {/* Global error */}
          {error && (
            <div className="mb-4 p-3 bg-sell/10 border border-sell/25 rounded-lg">
              <p className="text-sell text-sm flex items-center gap-2">
                <span>⚠</span> {error}
              </p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <Input
              label="Email"
              type="email"
              name="email"
              autoComplete="email"
              placeholder="trader@masi-bot.ai"
              value={credentials.email}
              error={fieldErrors.email}
              leftIcon={<span className="text-sm">✉</span>}
              onChange={(e) => {
                setCredentials((prev) => ({ ...prev, email: e.target.value }))
                setFieldErrors((prev) => ({ ...prev, email: undefined }))
              }}
            />

            <Input
              label="Mot de passe"
              type={showPassword ? 'text' : 'password'}
              name="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={credentials.password}
              error={fieldErrors.password}
              leftIcon={<span className="text-sm">🔒</span>}
              rightElement={
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="text-text-muted hover:text-text-secondary transition-colors text-sm"
                  tabIndex={-1}
                >
                  {showPassword ? '🙈' : '👁'}
                </button>
              }
              onChange={(e) => {
                setCredentials((prev) => ({ ...prev, password: e.target.value }))
                setFieldErrors((prev) => ({ ...prev, password: undefined }))
              }}
            />

            {/* Remember me + Forgot */}
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer select-none">
                <div className="relative">
                  <input
                    type="checkbox"
                    checked={credentials.rememberMe}
                    onChange={(e) =>
                      setCredentials((prev) => ({ ...prev, rememberMe: e.target.checked }))
                    }
                    className="sr-only peer"
                  />
                  <div
                    className={clsx(
                      'w-8 h-4 rounded-full transition-colors duration-200',
                      credentials.rememberMe ? 'bg-neutral' : 'bg-trading-bg-elevated',
                    )}
                  />
                  <div
                    className={clsx(
                      'absolute top-0.5 left-0.5 w-3 h-3 rounded-full bg-white',
                      'transition-transform duration-200 shadow-sm',
                      credentials.rememberMe && 'translate-x-4',
                    )}
                  />
                </div>
                <span className="text-sm text-text-secondary">Se souvenir</span>
              </label>

              {onForgotPassword && (
                <button
                  type="button"
                  onClick={() => onForgotPassword(credentials.email)}
                  className="text-sm text-neutral hover:text-neutral/80 transition-colors"
                >
                  Mot de passe oublié ?
                </button>
              )}
            </div>

            <Button
              type="submit"
              variant="primary"
              fullWidth
              size="lg"
              isLoading={loading}
            >
              {loading ? 'Connexion...' : 'Se connecter'}
            </Button>
          </form>
        </div>

        {/* Footer */}
        <p className="text-center text-text-muted text-xs mt-6">
          MASI Trading Bot · Bourse de Casablanca · {new Date().getFullYear()}
        </p>
        <p className="text-center text-text-muted text-[10px] mt-1">
          Données fournies à titre informatif uniquement. Pas de conseil financier.
        </p>
      </div>
    </div>
  )
}
