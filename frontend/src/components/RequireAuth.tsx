import { Navigate, Outlet } from 'react-router'

import { useCurrentUser } from '@/hooks/useCurrentUser'
import { ApiError } from '@/lib/api'

// Wraps every page that needs a signed-in user. Not signed in -> the login page.
export function RequireAuth() {
  const { data: user, error, isPending } = useCurrentUser()

  if (isPending) {
    return (
      <div className="text-muted-foreground flex min-h-screen items-center justify-center text-sm">
        Loading…
      </div>
    )
  }
  if (error instanceof ApiError && error.status === 401) {
    return <Navigate to="/login" replace />
  }
  if (error || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm">
        Could not reach MergeLens. Is the backend running?
      </div>
    )
  }
  return <Outlet />
}
