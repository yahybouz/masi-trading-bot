import React, { useState } from 'react'
import { clsx } from 'clsx'
import { MarketOverview } from './MarketOverview'
import { SignalCard } from '../signals/SignalCard'
import { CostGuardianWidget } from '../costs/CostGuardianWidget'
import { Card } from '../design-system/components/Card'
import { Button } from '../design-system/components/Button'
import { Badge, StatusBadge } from '../design-system/components/Badge'
import type { Signal } from '../signals/SignalCard'

// ============================================================
// TYPES
// ============================================================

export interface DashboardUser {
  name: string
  email: string
  role: 'admin' | 'trader' | 'viewer'
  avatarUrl?: string
}

export interface TradingDashboardProps {
  user?: DashboardUser
  onLogout?: () => void
}

type ActiveTab = 'overview' | 'signals' | 'costs' | 'settings'

// ============================================================
// MOCK DATA
// ============================================================

const MOCK_SIGNALS: Signal[] = [
  {
    id: '1',
    ticker: 'ATW',
    companyName: 'Attijariwafa Bank',
    signal: 'BUY',
    confidence: 87,
    price: 485.5,
    targetPrice: 525.0,
    stopLoss: 465.0,
    timeframe: '1D',
    indicators: {
      rsi: 62.4,
      macd: 'bullish',
      ma: 'above',
      volume: 'high',
    },
    generatedAt: new Date(Date.now() - 15 * 60 * 1000).toISOString(),
    reason: 'Rupture de résistance majeure avec volume élevé. RSI en zone haussière.',
  },
  {
    id: '2',
    ticker: 'BMCE',
    companyName: 'Bank of Africa',
    signal: 'SELL',
    confidence: 74,
    price: 185.2,
    targetPrice: 170.0,
    stopLoss: 192.0,
    timeframe: '4H',
    indicators: {
      rsi: 71.2,
      macd: 'bearish',
      ma: 'below',
      volume: 'normal',
    },
    generatedAt: new Date(Date.now() - 32 * 60 * 1000).toISOString(),
    reason: 'Survente technique. RSI en zone de surachat, divergence MACD baissière.',
  },
  {
    id: '3',
    ticker: 'IAM',
    companyName: 'Maroc Telecom',
    signal: 'HOLD',
    confidence: 58,
    price: 129.8,
    targetPrice: 135.0,
    stopLoss: 125.0,
    timeframe: '1W',
    indicators: {
      rsi: 52.1,
      macd: 'neutral',
      ma: 'above',
      volume: 'low',
    },
    generatedAt: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
    reason: 'Consolidation en cours. Attendre une confirmation directionnelle.',
  },
]

// ============================================================
// NAV TABS
// ============================================================

const TABS: { id: ActiveTab; label: string; icon: string }[] = [
  { id: 'overview', label: 'Marché', icon: '📊' },
  { id: 'signals', label: 'Signaux', icon: '⚡' },
  { id: 'costs', label: 'Coûts API', icon: '💰' },
  { id: 'settings', label: 'Paramètres', icon: '⚙️' },
]

// ============================================================
// COMPONENT
// ============================================================

export function TradingDashboard({ user, onLogout }: TradingDashboardProps) {
  const [activeTab, setActiveTab] = useState<ActiveTab>('overview')
  const [sidebarOpen, setSidebarOpen] = useState(true)

  const defaultUser: DashboardUser = user ?? {
    name: 'Trader MASI',
    email: 'trader@masi-bot.ai',
    role: 'admin',
  }

  return (
    <div className="min-h-screen bg-trading-bg text-text-primary flex flex-col">
      {/* TOP NAVIGATION */}
      <header className="sticky top-0 z-sticky border-b border-trading-border bg-trading-bg-secondary/95 backdrop-blur-sm">
        <div className="flex items-center justify-between h-14 px-4">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="text-text-muted hover:text-text-primary transition-colors"
            >
              ☰
            </button>
            <div className="flex items-center gap-2">
              <span className="text-buy font-bold text-lg">📈</span>
              <span className="font-semibold text-text-primary tracking-tight">
                MASI<span className="text-buy">Bot</span>
              </span>
            </div>
            <StatusBadge status="live" />
          </div>

          {/* Market ticker */}
          <div className="hidden md:flex items-center gap-6 font-mono text-sm">
            <TickerItem label="MASI" value="13,445.28" change={+1.54} />
            <TickerItem label="MADEX" value="10,892.43" change={+0.87} />
            <TickerItem label="USD/MAD" value="9.8542" change={-0.12} />
          </div>

          {/* User menu */}
          <div className="flex items-center gap-3">
            <Badge variant={defaultUser.role === 'admin' ? 'info' : 'default'} size="sm">
              {defaultUser.role.toUpperCase()}
            </Badge>
            <div className="hidden sm:block text-right">
              <p className="text-sm font-medium text-text-primary leading-none">{defaultUser.name}</p>
              <p className="text-xs text-text-muted mt-0.5">{defaultUser.email}</p>
            </div>
            <Button variant="ghost" size="sm" onClick={onLogout}>
              Déconnexion
            </Button>
          </div>
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* SIDEBAR */}
        <aside
          className={clsx(
            'border-r border-trading-border bg-trading-bg-secondary',
            'transition-all duration-300 shrink-0 overflow-hidden',
            sidebarOpen ? 'w-56' : 'w-0',
          )}
        >
          <nav className="p-3 space-y-1 pt-4">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={clsx(
                  'w-full flex items-center gap-3 px-3 py-2.5 rounded-lg',
                  'text-sm font-medium transition-all duration-150 text-left',
                  activeTab === tab.id
                    ? 'bg-neutral/10 text-neutral border border-neutral/20'
                    : 'text-text-secondary hover:bg-trading-bg-elevated hover:text-text-primary border border-transparent',
                )}
              >
                <span className="text-base">{tab.icon}</span>
                <span className="truncate">{tab.label}</span>
                {tab.id === 'signals' && (
                  <span className="ml-auto bg-buy text-trading-bg text-[10px] font-bold px-1.5 py-0.5 rounded-full">
                    {MOCK_SIGNALS.length}
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Sidebar footer */}
          <div className="absolute bottom-0 left-0 right-0 p-3 border-t border-trading-border">
            <div className="px-3 py-2">
              <p className="text-text-muted text-xs">MASI Trading Bot</p>
              <p className="text-text-muted text-[10px]">v1.0.0 · Build 2024</p>
            </div>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <main className="flex-1 overflow-auto">
          <div className="p-4 md:p-6 max-w-screen-2xl mx-auto">
            {activeTab === 'overview' && <MarketOverview />}

            {activeTab === 'signals' && (
              <div>
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h1 className="text-heading-xl font-bold text-text-primary">Signaux de Trading</h1>
                    <p className="text-text-muted text-sm mt-1">
                      {MOCK_SIGNALS.length} signaux actifs · Générés par IA
                    </p>
                  </div>
                  <Button variant="primary" size="sm" leftIcon="⚡">
                    Générer signaux
                  </Button>
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
                  {MOCK_SIGNALS.map((signal) => (
                    <SignalCard key={signal.id} signal={signal} />
                  ))}
                </div>
              </div>
            )}

            {activeTab === 'costs' && (
              <div>
                <div className="mb-6">
                  <h1 className="text-heading-xl font-bold text-text-primary">Coûts API</h1>
                  <p className="text-text-muted text-sm mt-1">Surveillance des coûts en temps réel</p>
                </div>
                <CostGuardianWidget />
              </div>
            )}

            {activeTab === 'settings' && (
              <div>
                <div className="mb-6">
                  <h1 className="text-heading-xl font-bold text-text-primary">Paramètres</h1>
                  <p className="text-text-muted text-sm mt-1">Configuration du bot de trading</p>
                </div>
                <Card>
                  <p className="text-text-muted text-sm">Paramètres en cours de développement...</p>
                </Card>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}

// ============================================================
// TICKER ITEM
// ============================================================

function TickerItem({
  label,
  value,
  change,
}: {
  label: string
  value: string
  change: number
}) {
  const isPositive = change >= 0
  return (
    <div className="flex items-center gap-2">
      <span className="text-text-muted text-xs">{label}</span>
      <span className="text-text-primary font-medium">{value}</span>
      <span className={clsx('text-xs', isPositive ? 'text-buy' : 'text-sell')}>
        {isPositive ? '+' : ''}
        {change}%
      </span>
    </div>
  )
}
