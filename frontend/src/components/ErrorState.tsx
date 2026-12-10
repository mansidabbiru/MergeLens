import { ApiError } from '@/lib/api'

// One way to show a failed request: our API's message when there is one.
export function ErrorState({ error }: { error: unknown }) {
  const message =
    error instanceof ApiError ? error.message : 'Something went wrong. Is the backend running?'
  const hint =
    error instanceof ApiError && error.code === 'rate_limited'
      ? ' GitHub limits how often we can ask; wait a few minutes.'
      : ''
  return (
    <div
      role="alert"
      className="border-destructive/40 text-destructive rounded-md border p-4 text-sm"
    >
      {message}
      {hint}
    </div>
  )
}
