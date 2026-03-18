import React, { useState, useEffect, useCallback } from 'react'
import { clsx } from 'clsx'
import { Card, CardHeader, StatCard } from '../design-system/components/Card'
import { Badge, StatusBadge } from '../design-system/components/Badge'
import { Button } from '../design-system/components/Button'

// ============================================================
// TYPES
// ============================================================

export type APIProvider = 'OpenAI' | 'Anthropic' | 'Alpha Vantage' | 'Boursorama' | 'Internal'

export interface APICost {
  provider: APIProvider
  endpoint: string
  calls: number
  tokens?: number
  costUSD: number
  budgetUSD: number
  lastCall: string   // ISO date
  status: 'ok' | 'warning' | 'critical'
}

export interface CostSummary {
  totalCostUSD: number
  totalBudgetUSD: number
  totalCalls: number
  totalTokens: number
  period: 'today' | 'week' | 'month'
  breakdown: APICost[]
}

export interface CostGuardianWidgetProps {
  refreshIntervalMs?: number
  onAlert?: (cost: APICost) => void
  className?: string
}

// ============================================================
// MOCK DATA
// ============================================================

const MOCK_COSTS: CostSummary = {
  totalCostUSD: 12.45,
  totalBudgetUSD: 50.0,
  totalCalls: 1247,
  totalTokens: 892340,
  period: 'today',
  breakdown: [
    {
      provider: 'OpenAI',
      endpoint: 'gpt-4o-mini (analysis)',
      calls: 523,
      tokens: 654230,
      costUSD: 7.85,
      budgetUSD: 25.0,
      lastCall: new Date(Date.now() - 2 * 60 * 1000).toISOString(),
      status: 'ok',
    },
    {
      provider: 'Anthropic',
      endpoint: 'claude-3-haiku (signals)',
      calls: 312,
      tokens: 238110,
      costUSD: 3.12,
      budgetUSD: 15.0,
      lastCall: new Date(Date.now() - 5 * 60 * 1000).toISOString(),
      status: 'ok',
    },
    {
      provider: 'Alpha Vantage',
      endpoint: 'MASI market data',
      calls: 412,
      costUSD: 1.24,
      budgetUSD: 5.0,
      lastCall: new Date(Date.now() - 30 * 1000).toISOString(),
      status: 'warning',
    },
    {
      provider: 'Boursorama',
      endpoint: 'scraping (Casablanca)',
      calls: 0,
      costUSD: 0.24,
      budgetUSD: 5.0,
      lastCall: new Date(Date.now() - 4 * 60 * 60 * 1000).toISOString(),
      status: 'ok',
    },
  ],
}

// ============================================================
// HELPERS
// ============================================================

function formatCost(usd: number): string {
  return `$${usd.toFixed(2)}`
}

function formatNumber(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`
  return n.toString()
}

function formatTimeAgo(isoString: string): string {
  const diffMs = Date.now() - new Date(isoString).getTime()
  const diffSec = Math.floor(diffMs / 1000)
  const diffMin = Math.floor(diffSec / 60)
  const diffH = Math.floor(diffMin / 60)

  if (diffH > 0) return `${diffH}h ago`
  if (diffMin > 0) return `${diffMin}m ago`
  return `${diffSec}s ago`
}

// ============================================================
// BUDGET BAR
// ============================================================

function BudgetBar({
  used,
  total,
  status,
}: {
  used: number
  total: number
  status: APICost['status']
}) {
  const pct = Math.min(100, (used / total) * 100)

  const barColor = {
    ok: 'bg-buy',
    warning: 'bg-amber-400',
    critical: 'bg-sell animate-pulse-sell',
  }[status]

  const textColor = {
    ok: 'text-buy',
    warning: 'text-amber-400',
    critical: 'text-sell',
  }[status]

  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className={clsx('font-mono font-semibold', textColor)}>{formatCost(used)}</span>
        <span className="text-text-muted">/ {formatCost(total)}</span>
      </div>
      <div className="h-1.5 bg-trading-bg-elevated rounded-full overflow-hidden">
        <div
          className={clsx('h-full rounded-full transition-all duration-700', barColor)}
          style={{ width: `${pct}%` }}
        />
      </div>
      <div className="text-right text-[10px] text-text-muted">{pct.toFixed(1)}%</div>
    </div>
  )
}

// ============================================================
// PROVIDER ICON
// ============================================================

function ProviderIcon({ provider }: { provider: APIProvider }) {
  const icons: Record<APIProvider, string> = {
    OpenAI: '🤖',
    Anthropic: '🧠',
    'Alpha Vantage': '📈',
    Boursorama: '🏦',
    Internal: '⚙️',
  }
  return <span title={provider}>{icons[provider]}</span>
}

// ============================================================
// COST ROW
// ============================================================

function CostRow({ cost }: { cost: APICost }) {
  const statusConfig = {
    ok: { badge: 'success' as const, label: 'OK' },
    warning: { badge: 'warning' as const, label: 'ALERTE' },
    critical: { badge: 'danger' as const, label: 'CRITIQUE' },
  }[cost.status]

  return (
    <div className="p-3 rounded-lg bg-trading-bg-elevated border border-trading-border hover:border-trading-border-bright transition-colors">
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="flex items-center gap-2 min-w-0">
          <ProviderIcon provider={cost.provider} />
          <div className="min-w-0">
            <p className="text-sm font-semibold text-text-primary truncate">{cost.provider}</p>
            <p className="text-xs text-text-muted truncate">{cost.endpoint}</p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Badge variant={statusConfig.badge} size="xs" dot>{statusConfig.label}</Badge>
        </div>
      </div>

      <BudgetBar used={cost.costUSD} total={cost.budgetUSD} status={cost.status} />

      <div className="flex justify-between mt-2 text-xs text-text-muted">
        <span className="font-mono">{formatNumber(cost.calls)} appels</span>
        {cost.tokens && (
          <span className="font-mono">{formatNumber(cost.tokens)} tokens</span>
        )}
        <span>{formatTimeAgo(cost.lastCall)}</span>
      </div>
    </div>
  )
}

// ============================================================
// MAIN WIDGET
// ============================================================

export function CostGuardianWidget({
  refreshIntervalMs = 30_000,
  onAlert,
  className,
}: CostGuardianWidgetProps) {
  const [data, setData] = useState<CostSummary>(MOCK_COSTS)
  const [isLoading, setIsLoading] = useState(false)
  const [lastRefresh, setLastRefresh] = useState(new Date())
  const [period, setPeriod] = useState<CostSummary['period']>('today')

  const refresh = useCallback(async () => {
    setIsLoading(true)
    try {
      // In production: const res = await fetch(`/api/costs?period=${period}`)
      // Simulate network delay
      await new Promise((r) => setTimeout(r, 600))
      setData({ ...MOCK_COSTS, period })
      setLastRefresh(new Date())

      // Check for alerts
      MOCK_COSTS.breakdown
        .filter((c) => c.status !== 'ok')
        .forEach((c) => onAlert?.(c))
    } finally {
      setIsLoading(false)
    }
  }, [period, onAlert])

  useEffect(() => {
    const interval = setInterval(refresh, refreshIntervalMs)
    return () => clearInterval(interval)
  }, [refresh, refreshIntervalMs])

  const totalPct = Math.min(100, (data.totalCostUSD / data.totalBudgetUSD) * 100)
  const totalStatus =
    totalPct >= 90 ? 'critical' : totalPct >= 70 ? 'warning' : 'ok'

  const alertCount = data.breakdown.filter((c) => c.status !== 'ok').length

  return (
    <div className={clsx('space-y-4', className)}>
      {/* Header card */}
      <Card variant="elevated">
        <div className="flex items-start justify-between flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-xs text-text-muted uppercase tracking-widest font-semibold">
                💰 Cost Guardian
              </span>
              <StatusBadge status="live" />
              {alertCount > 0 && (
                <Badge variant="warning" size="xs" dot pulse>
                  {alertCount} alerte{alertCount > 1 ? 's' : ''}
                </Badge>
              )}
            </div>
            <div className="flex items-baseline gap-3">
              <span className="font-mono text-4xl font-bold text-text-primary">
                {formatCost(data.totalCostUSD)}
              </span>
              <span className="text-text-muted text-lg">/ {formatCost(data.totalBudgetUSD)}</span>
            </div>
            <p className="text-text-muted text-xs mt-1">
              Mis à jour : {lastRefresh.toLocaleTimeString('fr-MA')}
            </p>
          </div>
          <div className="flex flex-col gap-2 items-end">
            <div className="flex gap-2">
              {(['today', 'week', 'month'] as const).map((p) => (
                <Button
                  key={p}
                  variant={period === p ? 'primary' : 'ghost'}
                  size="xs"
                  onClick={() => setPeriod(p)}
                >
                  {p === 'today' ? "Aujourd'hui" : p === 'week' ? 'Semaine' : 'Mois'}
                </Button>
              ))}
            </div>
            <Button
              variant="secondary"
              size="xs"
              isLoading={isLoading}
              onClick={refresh}
              leftIcon="↻"
            >
              Actualiser
            </Button>
          </div>
        </div>

        {/* Total budget bar */}
        <div className="mt-4">
          <BudgetBar used={data.totalCostUSD} total={data.totalBudgetUSD} status={totalStatus} />
        </div>
      </Card>

      {/* Quick stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <StatCard
          label="Appels API"
          value={formatNumber(data.totalCalls)}
          icon={<span className="text-lg">📡</span>}
        />
        <StatCard
          label="Tokens utilisés"
          value={formatNumber(data.totalTokens)}
          icon={<span className="text-lg">🔤</span>}
        />
        <StatCard
          label="Coût moyen/call"
          value={`$${((data.totalCostUSD / data.totalCalls) * 100).toFixed(3)}¢`}
          icon={<span className="text-lg">💲</span>}
        />
        <StatCard
          label="Budget restant"
          value={formatCost(data.totalBudgetUSD - data.totalCostUSD)}
          change={-(totalPct)}
          changeLabel="utilisé"
          variant={totalStatus === 'critical' ? 'sell' : totalStatus === 'warning' ? 'default' : 'default'}
        />
      </div>

      {/* Provider breakdown */}
      <Card>
        <CardHeader
          title="Détail par provider"
          subtitle={`${data.breakdown.length} APIs surveillées`}
          rightContent={
            <Badge variant={alertCount > 0 ? 'warning' : 'success'} size="sm" dot>
              {alertCount > 0 ? `${alertCount} alertes` : 'Tout OK'}
            </Badge>
          }
        />
        <div className="space-y-3">
          {data.breakdown.map((cost, i) => (
            <CostRow key={i} cost={cost} />
          ))}
        </div>
      </Card>

      {/* Cost projection */}
      <Card>
        <CardHeader title="Projection mensuelle" subtitle="Basé sur la consommation actuelle" />
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-center">
          <div className="p-4 rounded-lg bg-trading-bg-elevated border border-trading-border">
            <p className="text-text-muted text-xs uppercase tracking-wider mb-2">Projection mois</p>
            <p className="font-mono text-2xl font-bold text-amber-400">
              {formatCost(data.totalCostUSD * 30)}
            </p>
          </div>
          <div className="p-4 rounded-lg bg-trading-bg-elevated border border-trading-border">
            <p className="text-text-muted text-xs uppercase tracking-wider mb-2">Budget mensuel</p>
            <p className="font-mono text-2xl font-bold text-neutral">
              {formatCost(data.totalBudgetUSD * 30)}
            </p>
          </div>
          <div className="p-4 rounded-lg bg-trading-bg-elevated border border-buy/20">
            <p className="text-text-muted text-xs uppercase tracking-wider mb-2">Économies</p>
            <p className="font-mono text-2xl font-bold text-buy">
              {formatCost((data.totalBudgetUSD - data.totalCostUSD) * 30)}
            </p>
          </div>
        </div>
      </Card>
    </div>
  )
}
