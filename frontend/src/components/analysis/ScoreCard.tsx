import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import type { AnalysisDetail } from '@/lib/api'
import { cn, timeAgo } from '@/lib/utils'

import { RISK_STYLE } from './riskStyle'

// The headline: 0-100, its category, and whether any factor was missing data.
export function ScoreCard({ analysis }: { analysis: AnalysisDetail }) {
  const category = analysis.risk_category ?? 'medium'
  return (
    <Card>
      <CardContent className="flex flex-wrap items-center gap-6">
        <div
          className={cn(
            'flex size-24 flex-col items-center justify-center rounded-full',
            RISK_STYLE[category],
          )}
        >
          <span className="text-3xl font-bold" aria-label="Risk score">
            {analysis.risk_score}
          </span>
          <span className="text-xs">of 100</span>
        </div>
        <div className="space-y-1">
          <p className="text-lg font-semibold capitalize">{category} risk</p>
          <p className="text-muted-foreground text-sm">
            Commit {analysis.head_sha.slice(0, 7)} · analyzed{' '}
            {analysis.finished_at ? timeAgo(analysis.finished_at) : 'just now'} · scoring v
            {analysis.scoring_version}
          </p>
          {analysis.partial && (
            <Badge variant="outline" title="Some factors had no data and were scored 50">
              Partial data
            </Badge>
          )}
          {analysis.scan_error && (
            <p className="text-sm text-yellow-700">Security scan: {analysis.scan_error}</p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
