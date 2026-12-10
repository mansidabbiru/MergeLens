import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { getRepository, listPullRequests, listRepositories, type PrState } from '@/lib/api'

// Query keys name each piece of cached data. Refreshing writes GitHub's fresh answer
// straight into the cache under the same key, so the page updates without a second request.

export function useRepositories(page: number) {
  return useQuery({
    queryKey: ['repositories', page],
    queryFn: () => listRepositories(page),
    placeholderData: keepPreviousData, // keep the old page on screen while the next loads
  })
}

export function useRefreshRepositories(page: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => listRepositories(page, true),
    onSuccess: (data) => {
      queryClient.removeQueries({ queryKey: ['repositories'] }) // other pages are stale now
      queryClient.setQueryData(['repositories', page], data)
    },
  })
}

export function useRepository(repoId: number) {
  return useQuery({ queryKey: ['repository', repoId], queryFn: () => getRepository(repoId) })
}

export function usePullRequests(repoId: number, state: PrState, page: number) {
  return useQuery({
    queryKey: ['pull-requests', repoId, state, page],
    queryFn: () => listPullRequests(repoId, state, page),
    placeholderData: keepPreviousData,
  })
}

export function useRefreshPullRequests(repoId: number, state: PrState, page: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => listPullRequests(repoId, state, page, true),
    onSuccess: (data) => {
      queryClient.removeQueries({ queryKey: ['pull-requests', repoId] })
      queryClient.setQueryData(['pull-requests', repoId, state, page], data)
      void queryClient.invalidateQueries({ queryKey: ['repository', repoId] }) // new counts
    },
  })
}
