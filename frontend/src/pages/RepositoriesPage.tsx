import { ExternalLink, FolderGit2, Lock, Plus, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/layout/PageHeader'
import { LoadingState } from '@/components/LoadingState'
import { Pager } from '@/components/Pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useRefreshRepositories, useRepositories } from '@/hooks/useRepositories'
import { timeAgo } from '@/lib/utils'

export function RepositoriesPage() {
  const [page, setPage] = useState(1)
  const { data, error, isPending, refetch } = useRepositories(page)
  const refresh = useRefreshRepositories(page)

  const installButton = data?.install_url && (
    <Button asChild variant="outline">
      <a href={data.install_url} target="_blank" rel="noreferrer">
        <Plus aria-hidden /> Install on more repositories
      </a>
    </Button>
  )

  return (
    <>
      <PageHeader
        title="Repositories"
        description="Repositories where the MergeLens GitHub App is installed."
        actions={
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={() => refresh.mutate()}
              disabled={refresh.isPending || isPending}
            >
              <RefreshCw className={refresh.isPending ? 'animate-spin' : undefined} aria-hidden />
              {refresh.isPending ? 'Refreshing…' : 'Refresh from GitHub'}
            </Button>
            {installButton}
          </div>
        }
      />

      {refresh.error && <ErrorState error={refresh.error} />}
      {isPending && <LoadingState label="Loading repositories from GitHub…" />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}

      {data && data.total === 0 && (
        <Card>
          <CardHeader>
            <CardTitle>MergeLens is not installed on any repository yet</CardTitle>
            <CardDescription>
              Install the GitHub App on the repositories you want to analyze, for example
              mergelens-demo, then come back and click Refresh from GitHub.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {data && data.total > 0 && (
        <>
          <ul className="grid gap-3 sm:grid-cols-2">
            {data.items.map((repo) => (
              <li key={repo.id}>
                <Card className="hover:border-primary/50 gap-2 py-4 transition-colors">
                  <CardHeader className="px-4">
                    <CardTitle className="flex items-center gap-2">
                      <FolderGit2 className="text-muted-foreground size-4" aria-hidden />
                      <Link to={`/repositories/${repo.id}`} className="hover:underline">
                        {repo.full_name}
                      </Link>
                      {repo.private && (
                        <Badge variant="outline">
                          <Lock aria-hidden className="size-3" /> Private
                        </Badge>
                      )}
                    </CardTitle>
                    <CardDescription className="flex items-center gap-3">
                      <span>Default branch: {repo.default_branch}</span>
                      <span>
                        {repo.synced_at
                          ? `PRs synced ${timeAgo(repo.synced_at)}`
                          : 'PRs not synced yet'}
                      </span>
                      <a
                        href={repo.html_url}
                        target="_blank"
                        rel="noreferrer"
                        className="ml-auto inline-flex items-center gap-1 hover:underline"
                      >
                        GitHub <ExternalLink aria-hidden className="size-3" />
                      </a>
                    </CardDescription>
                  </CardHeader>
                </Card>
              </li>
            ))}
          </ul>
          <Pager page={page} perPage={data.per_page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
