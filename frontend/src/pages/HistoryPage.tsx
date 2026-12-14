import { History, SearchX } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { AnalysisTable } from '@/components/dashboard/AnalysisTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/layout/PageHeader'
import { LoadingState } from '@/components/LoadingState'
import { Pager } from '@/components/Pager'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { useHistory } from '@/hooks/useDashboard'
import type { AnalysisStatus, HistoryFilters, RiskCategory } from '@/lib/api'

const STATUSES: AnalysisStatus[] = ['succeeded', 'failed', 'running', 'queued']
const RISKS: RiskCategory[] = ['low', 'medium', 'high', 'critical']

const capitalize = (word: string) => word[0].toUpperCase() + word.slice(1)

interface FilterProps<T extends string> {
  label: string
  value: T | undefined
  options: T[]
  onChange: (value: T | undefined) => void
}

function Filter<T extends string>({ label, value, options, onChange }: FilterProps<T>) {
  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <select
        className="border-input bg-background h-8 rounded-md border px-2 text-sm"
        value={value ?? ''}
        onChange={(e) => onChange((e.target.value || undefined) as T | undefined)}
      >
        <option value="">All</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {capitalize(option)}
          </option>
        ))}
      </select>
    </label>
  )
}

export function HistoryPage() {
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState<HistoryFilters>({})
  const { data, error, isPending, isFetching, refetch } = useHistory(page, filters)
  const filtered = filters.status !== undefined || filters.risk !== undefined

  const setFilter = (change: HistoryFilters) => {
    setFilters((current) => ({ ...current, ...change }))
    setPage(1) // page 3 of the old list may not exist in the new one
  }

  return (
    <>
      <PageHeader title="History" description="Every analysis you have run, newest first." />

      {(filtered || (data && data.total > 0)) && (
        <div className="mb-4 flex flex-wrap items-center gap-4">
          <Filter
            label="Status"
            value={filters.status}
            options={STATUSES}
            onChange={(status) => setFilter({ status })}
          />
          <Filter
            label="Risk"
            value={filters.risk}
            options={RISKS}
            onChange={(risk) => setFilter({ risk })}
          />
          {isFetching && !isPending && <LoadingState label="Updating…" />}
        </div>
      )}

      {isPending && <LoadingState label="Loading your analyses…" />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}

      {data && data.total === 0 && !filtered && (
        <EmptyState
          icon={History}
          title="Nothing analyzed yet"
          description="Each time you analyze a pull request, the run is kept here with its score, so you can see how a PR's risk changed between commits."
          action={
            <Button asChild>
              <Link to="/repositories">Choose a repository</Link>
            </Button>
          }
        />
      )}
      {data && data.total === 0 && filtered && (
        <EmptyState
          icon={SearchX}
          title="No analyses match these filters"
          description="Try another status or risk level."
          action={
            <Button
              variant="outline"
              onClick={() => setFilter({ status: undefined, risk: undefined })}
            >
              Clear filters
            </Button>
          }
        />
      )}

      {data && data.total > 0 && (
        <>
          <Card className="py-2">
            <CardContent>
              <AnalysisTable items={data.items} />
            </CardContent>
          </Card>
          <Pager page={page} perPage={data.per_page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
