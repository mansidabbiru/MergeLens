import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { RiskCategory, RiskCount } from '@/lib/api'

// Risk is ordered, so one hue from light to dark: the darker the bar, the riskier.
// The category name sits under each bar and its count above it, so color is never the only cue.
const RAMP: Record<RiskCategory, string> = {
  low: '#fca5a5',
  medium: '#f87171',
  high: '#dc2626',
  critical: '#991b1b',
}

const LABEL: Record<RiskCategory, string> = {
  low: 'Low (0–30)',
  medium: 'Medium (31–60)',
  high: 'High (61–80)',
  critical: 'Critical (81–100)',
}

export function RiskChart({ distribution }: { distribution: RiskCount[] }) {
  const data = distribution.map((d) => ({ ...d, label: LABEL[d.category] }))
  return (
    <figure>
      <div className="h-56" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, right: 8, bottom: 0, left: -20 }}>
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={{ stroke: 'var(--border)' }}
              tick={{ fontSize: 12, fill: 'var(--muted-foreground)' }}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
              tick={{ fontSize: 12, fill: 'var(--muted-foreground)' }}
            />
            <Tooltip
              cursor={{ fill: 'var(--muted)' }}
              formatter={(value) => [`${value} pull requests`, 'Count']}
              contentStyle={{ fontSize: 12, borderRadius: 6 }}
            />
            <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={56}>
              {data.map((d) => (
                <Cell key={d.category} fill={RAMP[d.category]} />
              ))}
              <LabelList dataKey="count" position="top" fontSize={12} fill="var(--foreground)" />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      {/* The same numbers as a table, for screen readers. */}
      <table className="sr-only">
        <caption>Pull requests by risk level</caption>
        <thead>
          <tr>
            <th>Risk level</th>
            <th>Pull requests</th>
          </tr>
        </thead>
        <tbody>
          {data.map((d) => (
            <tr key={d.category}>
              <td>{d.label}</td>
              <td>{d.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  )
}
