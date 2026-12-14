import { RotateCw } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'

interface ErrorStateProps {
  error: unknown
  onRetry?: () => void // shows a "Try again" button
}

// One way to show a failed request: our API's message when there is one.
export function ErrorState({ error, onRetry }: ErrorStateProps) {
  const message =
    error instanceof ApiError ? error.message : 'Something went wrong. Is the backend running?'
  const hint =
    error instanceof ApiError && error.code === 'rate_limited'
      ? ' GitHub limits how often we can ask; wait a few minutes.'
      : ''
  return (
    <div
      role="alert"
      className="border-destructive/40 text-destructive flex items-center justify-between gap-4 rounded-md border p-4 text-sm"
    >
      <span>
        {message}
        {hint}
      </span>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCw aria-hidden /> Try again
        </Button>
      )}
    </div>
  )
}
