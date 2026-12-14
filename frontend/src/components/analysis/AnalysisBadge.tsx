import { Badge } from '@/components/ui/badge'
import type { AnalysisStatus, RiskCategory } from '@/lib/api'
import { cn } from '@/lib/utils'

import { RISK_STYLE } from './riskStyle'

interface AnalysisBadgeProps {
  analysis: {
    status: AnalysisStatus
    risk_score: number | null
    risk_category: RiskCategory | null
  } | null
}

// "72 · high" once scored; otherwise the analysis's status, or "Not analyzed".
export function AnalysisBadge({ analysis }: AnalysisBadgeProps) {
  if (!analysis) return <Badge variant="outline">Not analyzed</Badge>
  if (analysis.status !== 'succeeded' || analysis.risk_category === null) {
    return (
      <Badge
        variant={analysis.status === 'failed' ? 'outline' : 'secondary'}
        className={analysis.status === 'failed' ? 'border-destructive/40 text-destructive' : ''}
      >
        {analysis.status}
      </Badge>
    )
  }
  return (
    <Badge className={cn('border-transparent', RISK_STYLE[analysis.risk_category])}>
      {analysis.risk_score} · {analysis.risk_category}
    </Badge>
  )
}
