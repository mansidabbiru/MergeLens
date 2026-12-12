import type { RiskCategory, Severity } from '@/lib/api'

// One color per risk level, used by the score card, badges and the PR list.
export const RISK_STYLE: Record<RiskCategory, string> = {
  low: 'bg-green-100 text-green-800',
  medium: 'bg-yellow-100 text-yellow-800',
  high: 'bg-orange-100 text-orange-800',
  critical: 'bg-red-100 text-red-800',
}

export const SEVERITY_STYLE: Record<Severity, string> = {
  error: 'bg-red-100 text-red-800',
  warning: 'bg-yellow-100 text-yellow-800',
  info: 'bg-blue-100 text-blue-800',
}
