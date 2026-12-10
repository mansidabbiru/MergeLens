import { useEffect, useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { getHealth, type HealthResponse } from '@/lib/api'

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; health: HealthResponse }
  | { kind: 'error' }

// Day 1 proof that the frontend can reach the backend through the /api proxy.
// New pages use TanStack Query instead (see hooks/useRepositories.ts); this one stays as
// the plain-React example.
export function ApiStatus() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    let cancelled = false
    getHealth()
      .then((health) => !cancelled && setState({ kind: 'ok', health }))
      .catch(() => !cancelled && setState({ kind: 'error' }))
    return () => {
      cancelled = true
    }
  }, [])

  if (state.kind === 'loading') return <Badge variant="outline">Checking API…</Badge>
  if (state.kind === 'error') return <Badge variant="destructive">API unreachable</Badge>
  return (
    <Badge variant="secondary">
      API online · v{state.health.version} · {state.health.environment}
    </Badge>
  )
}
