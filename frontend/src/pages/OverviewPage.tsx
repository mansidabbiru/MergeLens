import { FileCode, FolderGit2, History } from 'lucide-react'
import { Link } from 'react-router'

import { ApiStatus } from '@/components/ApiStatus'
import { AnalysisTable } from '@/components/dashboard/AnalysisTable'
import { RiskChart } from '@/components/dashboard/RiskChart'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/layout/PageHeader'
import { LoadingState } from '@/components/LoadingState'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useOverview } from '@/hooks/useDashboard'
import type { Overview } from '@/lib/api'

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card className="gap-1">
      <CardHeader>
        <CardDescription>{label}</CardDescription>
        <CardTitle className="text-3xl tabular-nums">{value}</CardTitle>
        {hint && <p className="text-muted-foreground text-xs">{hint}</p>}
      </CardHeader>
    </Card>
  )
}

function Dashboard({ data }: { data: Overview }) {
  const scored = data.pull_requests_analyzed > 0
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Pull requests analyzed" value={String(data.pull_requests_analyzed)} />
        <Stat
          label="Average risk score"
          value={data.average_score === null ? '—' : data.average_score.toFixed(1)}
          hint="Out of 100, newest score per PR"
        />
        <Stat
          label="High or critical"
          value={String(data.high_or_critical)}
          hint="Score above 60"
        />
        <Stat label="Analyses run" value={String(data.analyses_run)} hint="Including re-runs" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Risk distribution</CardTitle>
            <CardDescription>Pull requests by their newest risk level.</CardDescription>
          </CardHeader>
          <CardContent>
            {scored ? (
              <RiskChart distribution={data.distribution} />
            ) : (
              <p className="text-muted-foreground text-sm">
                No analysis has finished yet. Scores appear here once one succeeds.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Most affected files</CardTitle>
            <CardDescription>Files changed by the most analyzed pull requests.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.top_files.length === 0 ? (
              <p className="text-muted-foreground text-sm">No changed files recorded yet.</p>
            ) : (
              <ol className="space-y-2 text-sm">
                {data.top_files.map((file) => (
                  <li
                    key={`${file.repository_full_name}/${file.path}`}
                    className="flex items-center gap-2"
                  >
                    <FileCode className="text-muted-foreground size-4 shrink-0" aria-hidden />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-mono text-xs">{file.path}</span>
                      <span className="text-muted-foreground block text-xs">
                        {file.repository_full_name}
                      </span>
                    </span>
                    <span className="text-muted-foreground text-xs whitespace-nowrap">
                      {file.pull_requests} PR{file.pull_requests === 1 ? '' : 's'} · max{' '}
                      {file.highest_score}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader className="flex flex-row items-center justify-between">
          <div className="space-y-1.5">
            <CardTitle>Recent analyses</CardTitle>
            <CardDescription>The latest runs, finished or not.</CardDescription>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link to="/history">
              <History aria-hidden /> View all
            </Link>
          </Button>
        </CardHeader>
        <CardContent>
          <AnalysisTable items={data.recent} />
        </CardContent>
      </Card>
    </>
  )
}

export function OverviewPage() {
  const { data, error, isPending, refetch } = useOverview()
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your pull request risk at a glance."
        actions={<ApiStatus />}
      />
      {isPending && <LoadingState label="Loading your dashboard…" />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}
      {data && data.analyses_run === 0 && (
        <EmptyState
          icon={FolderGit2}
          title="No analyses yet"
          description="Pick a repository, open one of its pull requests and click Analyze. Its risk score, the files it affects and any security findings will be summed up here."
          action={
            <Button asChild>
              <Link to="/repositories">Choose a repository</Link>
            </Button>
          }
        />
      )}
      {data && data.analyses_run > 0 && <Dashboard data={data} />}
    </>
  )
}
