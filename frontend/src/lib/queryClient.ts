import { QueryCache, QueryClient } from '@tanstack/react-query'

import { ApiError } from '@/lib/api'

// One cache for all server data in the app.
export function createQueryClient() {
  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({
      // Any 401 (e.g. the user removed the App on GitHub) means the session is over.
      // resetQueries forgets the cached user (so /login does not bounce back to /) and asks
      // /auth/me again; that fails too, and RequireAuth sends them to /login.
      onError: (error, query) => {
        if (error instanceof ApiError && error.status === 401 && query.queryKey[0] !== 'me') {
          void queryClient.resetQueries({ queryKey: ['me'] })
        }
      },
    }),
    defaultOptions: {
      queries: {
        // Retry network hiccups once, but never 4xx answers: they will not change.
        retry: (failureCount, error) =>
          !(error instanceof ApiError && error.status < 500) && failureCount < 1,
      },
    },
  })
  return queryClient
}
