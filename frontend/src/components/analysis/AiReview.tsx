import { Sparkles } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { AnalysisDetail, Recommendation, RecommendationKind } from '@/lib/api'

const SECTIONS: { kind: RecommendationKind; title: string }[] = [
  { kind: 'risk_explanation', title: 'Why this score' },
  { kind: 'affected_module', title: 'Where to look' },
  { kind: 'suggested_test', title: 'Tests to add or update' },
  { kind: 'review_action', title: 'Before you merge' },
]

function Item({ item }: { item: Recommendation }) {
  const evidence = item.basis === 'evidence'
  return (
    <li className={evidence ? 'border-l-2 border-blue-400 pl-3' : 'border-l-2 border-dashed pl-3'}>
      <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
        {item.title}
        <Badge
          variant={evidence ? 'secondary' : 'outline'}
          title={
            evidence
              ? 'Based on findings MergeLens computed'
              : "The AI's own suggestion: not a finding"
          }
        >
          {evidence ? 'Evidence' : 'Suggestion'}
        </Badge>
      </p>
      <p className="text-muted-foreground mt-1 text-sm">{item.body}</p>
      {item.evidence_refs && item.evidence_refs.length > 0 && (
        <p className="mt-1 flex flex-wrap gap-1">
          {item.evidence_refs.map((ref) => (
            <span key={ref.id} className="bg-muted rounded px-1.5 py-0.5 font-mono text-xs">
              {ref.label}
            </span>
          ))}
        </p>
      )}
    </li>
  )
}

// Gemini's explanation of the report. It only explains: the score above is computed by our
// own code, and "Evidence" items cite our findings while "Suggestion" items are the AI's ideas.
export function AiReview({ analysis }: { analysis: AnalysisDetail }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="size-4" aria-hidden /> AI review
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        {analysis.ai_status !== 'ok' ? (
          <p className="text-muted-foreground text-sm">
            AI unavailable. {analysis.ai_message ?? 'This analysis has no AI review.'} The score and
            everything below do not depend on it.
          </p>
        ) : (
          <>
            {analysis.summary && <p className="text-sm">{analysis.summary}</p>}
            {SECTIONS.map(({ kind, title }) => {
              const items = analysis.recommendations.filter((r) => r.kind === kind)
              if (items.length === 0) return null
              return (
                <section key={kind}>
                  <h3 className="mb-2 text-sm font-semibold">{title}</h3>
                  <ul className="space-y-3">
                    {items.map((item, i) => (
                      <Item key={i} item={item} />
                    ))}
                  </ul>
                </section>
              )
            })}
            <p className="text-muted-foreground text-xs">
              Written by Gemini from MergeLens's measurements. It can be wrong; check the evidence
              it cites.
            </p>
          </>
        )}
      </CardContent>
    </Card>
  )
}
