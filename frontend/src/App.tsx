import React, { useState, useCallback } from 'react'
import { TradingDashboard } from './dashboard/TradingDashboard'
import { LoginPage } from './auth/LoginPage'
import { authStorage } from './auth/LoginPage'
import type { LoginCredentials } from './auth/LoginPage'

// ============================================================
// APP ROOT
// ============================================================

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(authStorage.isAuthenticated())
  const [authError, setAuthError] = useState<string | undefined>()
  const [isLoading, setIsLoading] = useState(false)

  const handleLogin = useCallback(async (credentials: LoginCredentials) => {
    setIsLoading(true)
    setAuthError(undefined)

    try {
      // In production: call the API
      // const res = await fetch('/api/auth/login', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ email: credentials.email, password: credentials.password }),
      // })
      // if (!res.ok) throw new Error('Identifiants incorrects')
      // const { token } = await res.json()
      // authStorage.setToken(token)

      // Mock: accept any credentials for demo
      await new Promise((r) => setTimeout(r, 1000))
      const mockToken = `mock_jwt_${Date.now()}`
      authStorage.setToken(mockToken)
      setIsAuthenticated(true)
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Erreur de connexion')
      throw err
    } finally {
      setIsLoading(false)
    }
  }, [])

  const handleLogout = useCallback(() => {
    authStorage.removeToken()
    setIsAuthenticated(false)
  }, [])

  const handleForgotPassword = useCallback((email: string) => {
    console.log('Password reset requested for:', email)
    // In production: call the API
  }, [])

  if (!isAuthenticated) {
    return (
      <LoginPage
        onLogin={handleLogin}
        onForgotPassword={handleForgotPassword}
        isLoading={isLoading}
        error={authError}
      />
    )
  }

  return (
    <TradingDashboard
      user={{
        name: 'Trader MASI',
        email: 'trader@masi-bot.ai',
        role: 'admin',
      }}
      onLogout={handleLogout}
    />
  )
}
