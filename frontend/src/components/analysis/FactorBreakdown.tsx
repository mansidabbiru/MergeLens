import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { Factor, FactorKey } from '@/lib/api'

const LABELS: Record<FactorKey, string> = {
  changed_files: 'Size of the change',
  dependencies: 'Files that depend on it',
  complexity: 'Complexity',
  static_analysis: 'Security findings',
  tests: 'Tests',
}

// Each factor's 0-100 score, its weight, and the points it adds. The points add up to the
// total, so every point of the score can be explained.
export function FactorBreakdown({ factors }: { factors: Factor[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>How the score adds up</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="space-y-4">
          {factors.map((factor) => (
            <li key={factor.key}>
              <div className="flex items-baseline justify-between gap-2 text-sm">
                <span className="font-medium">
                  {LABELS[factor.key] ?? factor.key}{' '}
                  <span className="text-muted-foreground font-normal">
                    ({Math.round(factor.weight * 100)}%)
                  </span>
                  {!factor.available && (
                    <span className="text-muted-foreground font-normal"> · no data</span>
                  )}
                </span>
                <span className="tabular-nums">
                  {factor.score}/100 → <strong>{factor.points.toFixed(1)}</strong> pts
                </span>
              </div>
              <div
                className="bg-muted mt-1 h-2 overflow-hidden rounded-full"
                role="meter"
                aria-label={LABELS[factor.key] ?? factor.key}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={factor.score}
              >
                <div
                  className={factor.available ? 'bg-primary h-full' : 'h-full bg-gray-400'}
                  style={{ width: `${factor.score}%` }}
                />
              </div>
              <p className="text-muted-foreground mt-1 text-xs">{factor.detail}</p>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}
