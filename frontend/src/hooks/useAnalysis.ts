import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { getAnalysis, getPullRequest, startAnalysis } from '@/lib/api'

// How often the page asks "is it done yet?" while an analysis runs.
export const POLL_INTERVAL_MS = 2000

export const isActive = (analysis: { status: string } | undefined) =>
  analysis?.status === 'queued' || analysis?.status === 'running'

export function usePullRequest(prId: number) {
  return useQuery({ queryKey: ['pull-request', prId], queryFn: () => getPullRequest(prId) })
}

// One analysis. While it is queued or running, TanStack Query re-fetches it every 2 seconds;
// once it has succeeded or failed, refetchInterval returns false and polling stops.
export function useAnalysis(analysisId: number | null) {
  return useQuery({
    queryKey: ['analysis', analysisId],
    queryFn: () => getAnalysis(analysisId as number),
    enabled: analysisId !== null,
    refetchInterval: (query) => (isActive(query.state.data) ? POLL_INTERVAL_MS : false),
  })
}

export function useStartAnalysis(prId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => startAnalysis(prId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['pull-request', prId] })
      void queryClient.invalidateQueries({ queryKey: ['pull-requests'] }) // list badges
      void queryClient.invalidateQueries({ queryKey: ['overview'] })
      void queryClient.invalidateQueries({ queryKey: ['history'] })
    },
  })
}
