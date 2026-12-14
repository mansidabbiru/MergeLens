import {
  ArrowLeft,
  ExternalLink,
  GitMerge,
  GitPullRequest,
  GitPullRequestClosed,
  RefreshCw,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { AnalysisBadge } from '@/components/analysis/AnalysisBadge'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/layout/PageHeader'
import { LoadingState } from '@/components/LoadingState'
import { Pager } from '@/components/Pager'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { usePullRequests, useRefreshPullRequests, useRepository } from '@/hooks/useRepositories'
import type { PrState } from '@/lib/api'
import { timeAgo } from '@/lib/utils'

const STATES: { value: PrState; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'merged', label: 'Merged' },
  { value: 'closed', label: 'Closed' },
  { value: 'all', label: 'All' },
]

const STATE_ICON = {
  open: <GitPullRequest className="size-4 text-green-600" aria-label="Open" />,
  merged: <GitMerge className="size-4 text-purple-600" aria-label="Merged" />,
  closed: <GitPullRequestClosed className="size-4 text-red-600" aria-label="Closed" />,
}

export function RepositoryPage() {
  const repoId = Number(useParams().repoId)
  const [state, setState] = useState<PrState>('open')
  const [page, setPage] = useState(1)
  const repo = useRepository(repoId)
  const prs = usePullRequests(repoId, state, page)
  const refresh = useRefreshPullRequests(repoId, state, page)

  if (repo.error) return <ErrorState error={repo.error} onRetry={() => void repo.refetch()} />

  return (
    <>
      <Link
        to="/repositories"
        className="text-muted-foreground hover:text-foreground mb-4 inline-flex items-center gap-1 text-sm"
      >
        <ArrowLeft className="size-4" aria-hidden /> Repositories
      </Link>
      <PageHeader
        title={repo.data?.full_name ?? 'Repository'}
        description={
          repo.data
            ? `${repo.data.open_pr_count} open of ${repo.data.pr_count} pull requests`
            : undefined
        }
        actions={
          <Button
            variant="outline"
            onClick={() => refresh.mutate()}
            disabled={refresh.isPending || prs.isPending}
          >
            <RefreshCw className={refresh.isPending ? 'animate-spin' : undefined} aria-hidden />
            {refresh.isPending ? 'Refreshing…' : 'Refresh from GitHub'}
          </Button>
        }
      />

      <div role="tablist" aria-label="Pull request state" className="mb-4 flex gap-1">
        {STATES.map(({ value, label }) => (
          <Button
            key={value}
            role="tab"
            aria-selected={state === value}
            size="sm"
            variant={state === value ? 'secondary' : 'ghost'}
            onClick={() => {
              setState(value)
              setPage(1)
            }}
          >
            {label}
          </Button>
        ))}
      </div>

      {refresh.error && <ErrorState error={refresh.error} />}
      {prs.isPending && <LoadingState label="Loading pull requests…" />}
      {prs.error && <ErrorState error={prs.error} onRetry={() => void prs.refetch()} />}

      {prs.data && prs.data.total === 0 && (
        <EmptyState
          icon={GitPullRequest}
          title={`No ${state === 'all' ? '' : `${state} `}pull requests`}
          description="Opened one just now? Click Refresh from GitHub. To try MergeLens, open a pull request on mergelens-demo from one of its scenario branches."
        />
      )}

      {prs.data && prs.data.total > 0 && (
        <>
          <Card className="gap-0 py-0">
            <ul className="divide-y">
              {prs.data.items.map((pr) => (
                <li key={pr.id} className="flex items-center gap-3 px-4 py-3">
                  {STATE_ICON[pr.state]}
                  <div className="min-w-0 flex-1">
                    <Link to={`/pull-requests/${pr.id}`} className="font-medium hover:underline">
                      {pr.title}
                    </Link>{' '}
                    <a
                      href={pr.html_url}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={`Open #${pr.number} on GitHub`}
                      className="text-muted-foreground hover:text-foreground inline-flex"
                    >
                      <ExternalLink className="size-3" aria-hidden />
                    </a>
                    <p className="text-muted-foreground truncate text-xs">
                      #{pr.number} by {pr.author_login} · {pr.head_branch} → {pr.base_branch} ·
                      updated {timeAgo(pr.github_updated_at)}
                    </p>
                  </div>
                  <AnalysisBadge analysis={pr.latest_analysis} />
                </li>
              ))}
            </ul>
          </Card>
          <Pager
            page={page}
            perPage={prs.data.per_page}
            total={prs.data.total}
            onChange={setPage}
          />
        </>
      )}
    </>
  )
}
