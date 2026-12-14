import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { isActive, POLL_INTERVAL_MS } from '@/hooks/useAnalysis'
import { getOverview, listAnalyses, type HistoryFilters } from '@/lib/api'

// While an analysis is still running, keep asking so its row and the totals update by
// themselves when it finishes.
const pollWhileRunning = (items: { status: string }[] | undefined) =>
  items?.some(isActive) ? POLL_INTERVAL_MS : false

export function useOverview() {
  return useQuery({
    queryKey: ['overview'],
    queryFn: getOverview,
    refetchInterval: (query) => pollWhileRunning(query.state.data?.recent),
  })
}

export function useHistory(page: number, filters: HistoryFilters) {
  return useQuery({
    queryKey: ['history', page, filters],
    queryFn: () => listAnalyses(page, filters),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => pollWhileRunning(query.state.data?.items),
  })
}
