import { ArrowLeft, ExternalLink, Play, RotateCw } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { AiReview } from '@/components/analysis/AiReview'
import { AnalysisProgress } from '@/components/analysis/AnalysisProgress'
import { ChangedFiles } from '@/components/analysis/ChangedFiles'
import { DependencyGraph } from '@/components/analysis/DependencyGraph'
import { FactorBreakdown } from '@/components/analysis/FactorBreakdown'
import { Findings } from '@/components/analysis/Findings'
import { ScoreCard } from '@/components/analysis/ScoreCard'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/layout/PageHeader'
import { LoadingState } from '@/components/LoadingState'
import { Button } from '@/components/ui/button'
import { isActive, useAnalysis, usePullRequest, useStartAnalysis } from '@/hooks/useAnalysis'

// The PR Analysis page: start an analysis, watch it run, read the report.
export function PullRequestPage() {
  const prId = Number(useParams().prId)
  const pr = usePullRequest(prId)
  const start = useStartAnalysis(prId)
  // The analysis we just started, else the newest one the backend knows about.
  const [startedId, setStartedId] = useState<number | null>(null)
  const analysisId = startedId ?? pr.data?.latest_analysis?.id ?? null
  const analysis = useAnalysis(analysisId)

  if (pr.error) return <ErrorState error={pr.error} onRetry={() => void pr.refetch()} />
  if (pr.isPending) return <LoadingState label="Loading pull request…" />

  const data = analysis.data
  const running = isActive(data) || start.isPending
  const outdated = data?.status === 'succeeded' && data.head_sha !== pr.data.head_sha

  return (
    <>
      <Link
        to={`/repositories/${pr.data.repository.id}`}
        className="text-muted-foreground hover:text-foreground mb-4 inline-flex items-center gap-1 text-sm"
      >
        <ArrowLeft className="size-4" aria-hidden /> {pr.data.repository.full_name}
      </Link>
      <PageHeader
        title={`#${pr.data.number} ${pr.data.title}`}
        description={`${pr.data.head_branch} → ${pr.data.base_branch} · ${pr.data.changed_files_count} files, +${pr.data.additions} −${pr.data.deletions}`}
        actions={
          <div className="flex gap-2">
            <Button variant="outline" asChild>
              <a href={pr.data.html_url} target="_blank" rel="noreferrer">
                <ExternalLink aria-hidden /> GitHub
              </a>
            </Button>
            <Button
              onClick={() => start.mutate(undefined, { onSuccess: (s) => setStartedId(s.id) })}
              disabled={running}
            >
              {data ? <RotateCw aria-hidden /> : <Play aria-hidden />}
              {running ? 'Analyzing…' : data ? 'Analyze again' : 'Analyze'}
            </Button>
          </div>
        }
      />

      {start.error && <ErrorState error={start.error} />}
      {analysis.error && (
        <ErrorState error={analysis.error} onRetry={() => void analysis.refetch()} />
      )}

      {analysisId === null && !start.isPending && (
        <p className="text-muted-foreground text-sm">
          This pull request has not been analyzed yet. Click Analyze to download its code, trace
          what it affects, run the security rules and score the risk.
        </p>
      )}

      {data && isActive(data) && <AnalysisProgress analysis={data} />}

      {data?.status === 'failed' && (
        <div
          role="alert"
          className="border-destructive/40 text-destructive rounded-md border p-4 text-sm"
        >
          The analysis failed: {data.error_message ?? 'unknown error'}. Click Analyze again to
          retry.
        </div>
      )}

      {data?.status === 'succeeded' && (
        <div className="space-y-6">
          {outdated && (
            <p className="rounded-md border border-yellow-300 bg-yellow-50 p-3 text-sm text-yellow-800">
              New commits were pushed since this analysis. Click Analyze again for an up-to-date
              score.
            </p>
          )}
          <div className="grid gap-6 lg:grid-cols-2">
            <ScoreCard analysis={data} />
            <FactorBreakdown factors={data.factors} />
          </div>
          <AiReview analysis={data} />
          <Findings findings={data.findings} warnings={data.scan_warnings} />
          <DependencyGraph analysis={data} />
          <ChangedFiles files={data.changed_files} />
        </div>
      )}
    </>
  )
}
