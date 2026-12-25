import React from 'react'

const PALETTE = ['#0F766E', '#0284C7', '#0D9488', '#475569', '#D97706', '#DC2626']

export function BarChart({
  data,
  height = 170,
  emptyLabel = 'No recorded data yet.',
}: {
  data: Array<{ label: string; value: number; color?: string }>
  height?: number
  emptyLabel?: string
}) {
  if (!data.length || data.every((d) => d.value === 0)) {
    return <p className="empty-state">{emptyLabel}</p>
  }
  const max = Math.max(...data.map((d) => d.value), 1)
  return (
    <div className="chart-bars" style={{ minHeight: height }} role="img" aria-label="Bar chart">
      {data.map((item, idx) => {
        const pct = Math.max((item.value / max) * 100, item.value > 0 ? 4 : 0)
        return (
          <div className="chart-bar-col" key={`${item.label}-${idx}`} title={`${item.label}: ${item.value}`}>
            <span className="chart-bar-value">{item.value}</span>
            <div className="chart-bar-track">
              <div
                className="chart-bar-fill"
                style={{
                  height: `${pct}%`,
                  background: item.color || PALETTE[idx % PALETTE.length],
                }}
              />
            </div>
            <span className="chart-bar-label">{item.label}</span>
          </div>
        )
      })}
    </div>
  )
}

export function DonutChart({
  data,
  centerLabel,
  emptyLabel = 'No recorded data yet.',
}: {
  data: Array<{ label: string; value: number; color?: string }>
  centerLabel?: string
  emptyLabel?: string
}) {
  const total = data.reduce((sum, item) => sum + item.value, 0)
  if (!data.length || total === 0) {
    return <p className="empty-state">{emptyLabel}</p>
  }
  const radius = 52
  const circumference = 2 * Math.PI * radius
  let offset = 0

  return (
    <div className="donut-wrap">
      <svg width="140" height="140" viewBox="0 0 140 140" aria-label={centerLabel || 'Distribution chart'}>
        <circle cx="70" cy="70" r={radius} fill="none" stroke="#E2E8F0" strokeWidth="18" />
        {data.map((item, idx) => {
          const slice = (item.value / total) * circumference
          const dashOffset = -offset
          offset += slice
          return (
            <circle
              key={item.label}
              cx="70"
              cy="70"
              r={radius}
              fill="none"
              stroke={item.color || PALETTE[idx % PALETTE.length]}
              strokeWidth="18"
              strokeDasharray={`${slice} ${circumference - slice}`}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 70 70)"
            />
          )
        })}
        <text x="70" y="68" textAnchor="middle" className="donut-number">{total}</text>
        {centerLabel && <text x="70" y="84" textAnchor="middle" className="donut-caption">{centerLabel}</text>}
      </svg>
      <ul className="donut-legend">
        {data.map((item, idx) => (
          <li key={item.label}>
            <span className="legend-dot" style={{ background: item.color || PALETTE[idx % PALETTE.length] }} />
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </li>
        ))}
      </ul>
    </div>
  )
}
