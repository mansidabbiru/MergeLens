import { Loader2 } from 'lucide-react'

import type { AnalysisSummary } from '@/lib/api'

const STAGES = ['queued', 'listing files', 'downloading', 'analyzing', 'saving', 'ai review']

// Shown while the background job runs. The stage comes from the backend on every poll.
export function AnalysisProgress({ analysis }: { analysis: AnalysisSummary }) {
  const current = analysis.stage ?? analysis.status
  const index = Math.max(0, STAGES.indexOf(current))
  return (
    <div role="status" className="rounded-md border p-4 text-sm">
      <p className="flex items-center gap-2 font-medium">
        <Loader2 className="size-4 animate-spin" aria-hidden />
        Analyzing… {current}
      </p>
      <ol className="mt-3 flex flex-wrap gap-2">
        {STAGES.map((stage, i) => (
          <li
            key={stage}
            className={
              i < index
                ? 'text-muted-foreground line-through'
                : i === index
                  ? 'font-medium'
                  : 'text-muted-foreground'
            }
          >
            {i + 1}. {stage}
          </li>
        ))}
      </ol>
      <p className="text-muted-foreground mt-2 text-xs">
        This usually takes under a minute. You can leave this page; the analysis keeps running.
      </p>
    </div>
  )
}
