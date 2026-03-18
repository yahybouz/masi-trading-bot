import React, { useState } from 'react'
import { clsx } from 'clsx'
import { Card, CardHeader } from '../design-system/components/Card'
import { Button } from '../design-system/components/Button'
import { Badge } from '../design-system/components/Badge'
import {
  SignalBadge,
  ConfidenceBar,
  SignalIndicator,
} from '../design-system/components/SignalBadge'
import type { SignalType } from '../design-system/tokens'

// ============================================================
// TYPES
// ============================================================

export type MACDSignal = 'bullish' | 'bearish' | 'neutral'
export type MAPosition = 'above' | 'below' | 'at'
export type VolumeLevel = 'high' | 'normal' | 'low'
export type Timeframe = '1m' | '5m' | '15m' | '1H' | '4H' | '1D' | '1W'

export interface SignalIndicators {
  rsi: number
  macd: MACDSignal
  ma: MAPosition
  volume: VolumeLevel
  bollingerBand?: 'upper' | 'middle' | 'lower'
  stochastic?: number
}

export interface Signal {
  id: string
  ticker: string
  companyName: string
  signal: SignalType
  confidence: number         // 0–100
  price: number
  targetPrice: number
  stopLoss: number
  timeframe: Timeframe
  indicators: SignalIndicators
  generatedAt: string        // ISO date string
  reason: string
  sector?: string
  marketCap?: number
}

export interface SignalCardProps {
  signal: Signal
  onDismiss?: (id: string) => void
  onViewDetails?: (id: string) => void
  onExecute?: (id: string) => void
  className?: string
}

// ============================================================
// HELPERS
// ============================================================

function formatTimeAgo(isoString: string): string {
  const now = Date.now()
  const then = new Date(isoString).getTime()
  const diffMs = now - then
  const diffMin = Math.floor(diffMs / 60000)
  const diffH = Math.floor(diffMin / 60)

  if (diffH > 0) return `il y a ${diffH}h${diffMin % 60 > 0 ? ` ${diffMin % 60}m` : ''}`
  if (diffMin > 0) return `il y a ${diffMin}m`
  return "à l'instant"
}

function formatPrice(price: number): string {
  return price.toLocaleString('fr-MA', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function calcRiskReward(entry: number, target: number, stop: number): string {
  const reward = Math.abs(target - entry)
  const risk = Math.abs(entry - stop)
  if (risk === 0) return 'N/A'
  return (reward / risk).toFixed(2)
}

// ============================================================
// INDICATOR DISPLAY
// ============================================================

function IndicatorRow({
  label,
  value,
  color,
}: {
  label: string
  value: string
  color?: 'buy' | 'sell' | 'hold' | 'neutral'
}) {
  const colorClass = {
    buy: 'text-buy',
    sell: 'text-sell',
    hold: 'text-hold',
    neutral: 'text-text-secondary',
    undefined: 'text-text-secondary',
  }[color ?? 'undefined']

  return (
    <div className="flex items-center justify-between py-1">
      <span className="text-xs text-text-muted">{label}</span>
      <span className={clsx('text-xs font-mono font-semibold', colorClass)}>{value}</span>
    </div>
  )
}

// ============================================================
// RSI GAUGE
// ============================================================

function RSIGauge({ value }: { value: number }) {
  const color =
    value >= 70 ? '#ff4466' : value <= 30 ? '#00ff88' : '#6b7280'
  const label =
    value >= 70 ? 'Surachat' : value <= 30 ? 'Survente' : 'Neutre'

  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-text-muted">RSI</span>
        <span className="font-mono font-semibold" style={{ color }}>
          {value.toFixed(1)} · {label}
        </span>
      </div>
      <div className="relative h-2 bg-trading-bg-elevated rounded-full overflow-hidden">
        {/* Zones */}
        <div className="absolute left-0 top-0 bottom-0 w-[30%] bg-buy/10 rounded-l-full" />
        <div className="absolute right-0 top-0 bottom-0 w-[30%] bg-sell/10 rounded-r-full" />
        {/* Indicator */}
        <div
          className="absolute top-0.5 bottom-0.5 w-1.5 -ml-0.75 rounded-full transition-all duration-700"
          style={{ left: `${value}%`, backgroundColor: color }}
        />
      </div>
      <div className="flex justify-between text-[10px] text-text-muted">
        <span>0 Survente</span>
        <span>Surachat 100</span>
      </div>
    </div>
  )
}

// ============================================================
// SIGNAL CARD
// ============================================================

export function SignalCard({
  signal,
  onDismiss,
  onViewDetails,
  onExecute,
  className,
}: SignalCardProps) {
  const [expanded, setExpanded] = useState(false)

  const cardVariant =
    signal.signal === 'BUY' ? 'buy' : signal.signal === 'SELL' ? 'sell' : 'default'

  const priceChange = ((signal.targetPrice - signal.price) / signal.price) * 100
  const isPositiveTarget = priceChange >= 0
  const rr = calcRiskReward(signal.price, signal.targetPrice, signal.stopLoss)

  const macdColor =
    signal.indicators.macd === 'bullish'
      ? 'buy'
      : signal.indicators.macd === 'bearish'
      ? 'sell'
      : 'neutral'

  const volumeColor =
    signal.indicators.volume === 'high'
      ? 'buy'
      : signal.indicators.volume === 'low'
      ? 'sell'
      : 'neutral'

  return (
    <Card variant={cardVariant} padding="none" className={clsx('overflow-hidden animate-slide-up', className)}>
      {/* Header */}
      <div className="p-4 pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-0.5">
              <span className="font-mono text-lg font-bold text-text-primary">
                {signal.ticker}
              </span>
              <SignalBadge
                signal={signal.signal}
                size="md"
                variant="filled"
                animated={signal.confidence >= 80}
              />
              <Badge variant="default" size="xs">{signal.timeframe}</Badge>
            </div>
            <p className="text-text-muted text-xs truncate">{signal.companyName}</p>
          </div>
          {onDismiss && (
            <button
              onClick={() => onDismiss(signal.id)}
              className="text-text-muted hover:text-text-primary transition-colors shrink-0 text-lg leading-none"
              title="Fermer"
            >
              ×
            </button>
          )}
        </div>

        {/* Price row */}
        <div className="flex items-baseline gap-3 mt-3">
          <span className="font-mono text-2xl font-bold text-text-primary">
            {formatPrice(signal.price)}
          </span>
          <span className="text-text-muted text-xs">MAD</span>
        </div>

        {/* Confidence */}
        <div className="mt-3">
          <ConfidenceBar
            confidence={signal.confidence}
            signal={signal.signal}
            showLabel
          />
        </div>
      </div>

      {/* Targets */}
      <div className="px-4 py-3 bg-trading-bg/40 border-y border-trading-border/50 grid grid-cols-3 gap-2 text-center">
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-wider mb-1">Entrée</p>
          <p className="font-mono text-sm font-semibold text-text-primary">
            {formatPrice(signal.price)}
          </p>
        </div>
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-wider mb-1">Objectif</p>
          <p className={clsx('font-mono text-sm font-semibold', isPositiveTarget ? 'text-buy' : 'text-sell')}>
            {formatPrice(signal.targetPrice)}
            <span className="text-[10px] ml-1">
              ({isPositiveTarget ? '+' : ''}{priceChange.toFixed(1)}%)
            </span>
          </p>
        </div>
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-wider mb-1">Stop Loss</p>
          <p className="font-mono text-sm font-semibold text-sell">
            {formatPrice(signal.stopLoss)}
          </p>
        </div>
      </div>

      {/* Risk/Reward */}
      <div className="px-4 py-2 flex items-center justify-between border-b border-trading-border/50">
        <span className="text-xs text-text-muted">Risque/Rendement</span>
        <span className={clsx('font-mono text-sm font-bold', parseFloat(rr) >= 2 ? 'text-buy' : 'text-amber-400')}>
          1:{rr}
        </span>
      </div>

      {/* Reason */}
      <div className="px-4 py-3">
        <p className="text-xs text-text-secondary leading-relaxed">{signal.reason}</p>
      </div>

      {/* Expandable indicators */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-4 py-2 text-xs text-text-muted hover:text-text-secondary flex items-center justify-between border-t border-trading-border/50 transition-colors"
      >
        <span>Indicateurs techniques</span>
        <span className={clsx('transition-transform duration-200', expanded && 'rotate-180')}>
          ▼
        </span>
      </button>

      {expanded && (
        <div className="px-4 pb-4 space-y-3 border-t border-trading-border/30">
          <div className="pt-3">
            <RSIGauge value={signal.indicators.rsi} />
          </div>
          <div className="divide-y divide-trading-border/30">
            <IndicatorRow
              label="MACD"
              value={signal.indicators.macd.toUpperCase()}
              color={macdColor}
            />
            <IndicatorRow
              label="Moyenne mobile"
              value={signal.indicators.ma === 'above' ? 'Au-dessus' : signal.indicators.ma === 'below' ? 'En dessous' : 'Sur la MM'}
              color={signal.indicators.ma === 'above' ? 'buy' : signal.indicators.ma === 'below' ? 'sell' : 'neutral'}
            />
            <IndicatorRow
              label="Volume"
              value={signal.indicators.volume === 'high' ? 'Élevé ↑' : signal.indicators.volume === 'low' ? 'Faible ↓' : 'Normal'}
              color={volumeColor}
            />
          </div>
        </div>
      )}

      {/* Footer actions */}
      <div className="px-4 py-3 border-t border-trading-border/50 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <SignalIndicator signal={signal.signal} />
          <span className="text-text-muted text-xs">{formatTimeAgo(signal.generatedAt)}</span>
        </div>
        <div className="flex gap-2">
          {onViewDetails && (
            <Button
              variant="ghost"
              size="xs"
              onClick={() => onViewDetails(signal.id)}
            >
              Détails
            </Button>
          )}
          {onExecute && (
            <Button
              variant={signal.signal === 'BUY' ? 'success' : signal.signal === 'SELL' ? 'danger' : 'secondary'}
              size="xs"
              onClick={() => onExecute(signal.id)}
            >
              {signal.signal === 'BUY' ? 'Acheter' : signal.signal === 'SELL' ? 'Vendre' : 'Surveiller'}
            </Button>
          )}
        </div>
      </div>
    </Card>
  )
}
