import React, { useState, useEffect } from 'react'
import { clsx } from 'clsx'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { Card, CardHeader, StatCard } from '../design-system/components/Card'
import { Badge, StatusBadge } from '../design-system/components/Badge'
import { SignalBadge } from '../design-system/components/SignalBadge'
import type { SignalType } from '../design-system/tokens'

// ============================================================
// TYPES
// ============================================================

export interface MASIDataPoint {
  time: string
  value: number
  volume?: number
}

export interface TopMover {
  ticker: string
  name: string
  price: number
  change: number
  changePercent: number
  signal: SignalType
  volume: number
}

export interface MarketOverviewProps {
  masiIndex?: number
  masiChange?: number
  masiChangePercent?: number
  chartData?: MASIDataPoint[]
  topMovers?: TopMover[]
  isLive?: boolean
  lastUpdated?: string
  className?: string
}

// ============================================================
// MOCK DATA (replaced by API in production)
// ============================================================

const MOCK_CHART_DATA: MASIDataPoint[] = [
  { time: '09:30', value: 13240, volume: 125000 },
  { time: '10:00', value: 13285, volume: 145000 },
  { time: '10:30', value: 13262, volume: 98000 },
  { time: '11:00', value: 13301, volume: 167000 },
  { time: '11:30', value: 13318, volume: 189000 },
  { time: '12:00', value: 13295, volume: 112000 },
  { time: '12:30', value: 13340, volume: 203000 },
  { time: '13:00', value: 13362, volume: 178000 },
  { time: '13:30', value: 13389, volume: 221000 },
  { time: '14:00', value: 13375, volume: 156000 },
  { time: '14:30', value: 13412, volume: 245000 },
  { time: '15:00', value: 13445, volume: 289000 },
]

const MOCK_TOP_MOVERS: TopMover[] = [
  { ticker: 'ATW', name: 'Attijariwafa Bank', price: 485.5, change: 12.5, changePercent: 2.64, signal: 'BUY', volume: 45230 },
  { ticker: 'BMCE', name: 'Bank of Africa', price: 185.2, change: -3.8, changePercent: -2.01, signal: 'SELL', volume: 32100 },
  { ticker: 'IAM', name: 'Maroc Telecom', price: 129.8, change: 0.8, changePercent: 0.62, signal: 'HOLD', volume: 28900 },
  { ticker: 'BCP', name: 'Banque Centrale Populaire', price: 240.0, change: 5.0, changePercent: 2.13, signal: 'BUY', volume: 19800 },
  { ticker: 'CIH', name: 'CIH Bank', price: 315.0, change: -1.0, changePercent: -0.32, signal: 'HOLD', volume: 12400 },
]

// ============================================================
// CUSTOM TOOLTIP
// ============================================================

function CustomTooltip({ active, payload, label }: {
  active?: boolean
  payload?: Array<{ value: number }>
  label?: string
}) {
  if (!active || !payload?.length) return null

  return (
    <div className="bg-trading-bg-elevated border border-trading-border rounded-lg p-3 shadow-card">
      <p className="text-text-muted text-xs mb-1">{label}</p>
      <p className="font-mono text-text-primary font-semibold">
        {payload[0].value.toLocaleString('fr-MA', { minimumFractionDigits: 2 })}
      </p>
    </div>
  )
}

// ============================================================
// COMPONENT
// ============================================================

export function MarketOverview({
  masiIndex = 13445.28,
  masiChange = 204.36,
  masiChangePercent = 1.54,
  chartData = MOCK_CHART_DATA,
  topMovers = MOCK_TOP_MOVERS,
  isLive = true,
  lastUpdated,
  className,
}: MarketOverviewProps) {
  const [currentTime, setCurrentTime] = useState(new Date())
  const isPositive = masiChange >= 0

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className={clsx('space-y-4', className)}>
      {/* MASI Index Header */}
      <Card variant="elevated">
        <div className="flex items-start justify-between flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-xs text-text-muted uppercase tracking-widest font-semibold">
                MASI Index
              </span>
              <StatusBadge status={isLive ? 'live' : 'offline'} />
            </div>
            <div className="flex items-baseline gap-3">
              <span className="font-mono text-4xl font-bold text-text-primary">
                {masiIndex.toLocaleString('fr-MA', { minimumFractionDigits: 2 })}
              </span>
              <span
                className={clsx(
                  'font-mono text-lg font-semibold',
                  isPositive ? 'text-buy' : 'text-sell',
                )}
              >
                {isPositive ? '+' : ''}
                {masiChange.toFixed(2)} ({isPositive ? '+' : ''}
                {masiChangePercent.toFixed(2)}%)
              </span>
            </div>
            <p className="text-text-muted text-xs mt-1">
              {lastUpdated ?? `Mis à jour à ${currentTime.toLocaleTimeString('fr-MA')}`}
            </p>
          </div>

          <div className="flex flex-col items-end gap-2">
            <Badge variant={isPositive ? 'buy' : 'sell'} size="md" dot>
              {isPositive ? 'HAUSSIER' : 'BAISSIER'}
            </Badge>
            <span className="text-text-muted text-xs">Bourse de Casablanca</span>
          </div>
        </div>

        {/* Chart */}
        <div className="mt-6 h-48">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 4, right: 4, left: 4, bottom: 4 }}>
              <defs>
                <linearGradient id="masiGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop
                    offset="5%"
                    stopColor={isPositive ? '#00ff88' : '#ff4466'}
                    stopOpacity={0.15}
                  />
                  <stop
                    offset="95%"
                    stopColor={isPositive ? '#00ff88' : '#ff4466'}
                    stopOpacity={0}
                  />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" vertical={false} />
              <XAxis
                dataKey="time"
                tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                domain={['auto', 'auto']}
                tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                axisLine={false}
                tickLine={false}
                width={60}
                tickFormatter={(v) => v.toLocaleString()}
              />
              <Tooltip content={<CustomTooltip />} />
              <Area
                type="monotone"
                dataKey="value"
                stroke={isPositive ? '#00ff88' : '#ff4466'}
                strokeWidth={2}
                fill="url(#masiGradient)"
                dot={false}
                activeDot={{ r: 4, fill: isPositive ? '#00ff88' : '#ff4466', stroke: '#0a0e1a' }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Quick Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <StatCard label="Volume" value="2.4M MAD" change={12.3} changeLabel="vs hier" />
        <StatCard label="Valeurs en hausse" value="45" icon={<span className="text-buy text-lg">↑</span>} />
        <StatCard label="Valeurs en baisse" value="23" icon={<span className="text-sell text-lg">↓</span>} />
        <StatCard label="Valeurs stables" value="12" icon={<span className="text-hold text-lg">→</span>} />
      </div>

      {/* Top Movers */}
      <Card variant="default">
        <CardHeader
          title="Top Mouvements"
          subtitle="Valeurs les plus actives du marché"
          rightContent={<Badge variant="info" size="sm">MASI</Badge>}
        />
        <div className="space-y-2">
          {topMovers.map((mover) => (
            <TopMoverRow key={mover.ticker} mover={mover} />
          ))}
        </div>
      </Card>
    </div>
  )
}

// ============================================================
// TOP MOVER ROW
// ============================================================

function TopMoverRow({ mover }: { mover: TopMover }) {
  const isPositive = mover.change > 0
  const isNegative = mover.change < 0

  return (
    <div
      className={clsx(
        'flex items-center gap-3 px-3 py-2.5 rounded-lg',
        'hover:bg-trading-bg-elevated transition-colors duration-150 cursor-pointer',
        'border border-transparent hover:border-trading-border',
      )}
    >
      {/* Ticker */}
      <div className="w-16 shrink-0">
        <span className="font-mono text-sm font-semibold text-text-primary">{mover.ticker}</span>
      </div>

      {/* Name */}
      <div className="flex-1 min-w-0">
        <span className="text-sm text-text-secondary truncate block">{mover.name}</span>
        <span className="text-xs text-text-muted">
          Vol: {mover.volume.toLocaleString('fr-MA')}
        </span>
      </div>

      {/* Price */}
      <div className="text-right shrink-0">
        <span className="font-mono text-sm font-semibold text-text-primary block">
          {mover.price.toFixed(2)}
        </span>
        <span
          className={clsx(
            'font-mono text-xs font-medium',
            isPositive && 'text-buy',
            isNegative && 'text-sell',
            !isPositive && !isNegative && 'text-text-muted',
          )}
        >
          {isPositive && '+'}
          {mover.changePercent.toFixed(2)}%
        </span>
      </div>

      {/* Signal */}
      <div className="shrink-0">
        <SignalBadge signal={mover.signal} size="sm" variant="outlined" />
      </div>
    </div>
  )
}
