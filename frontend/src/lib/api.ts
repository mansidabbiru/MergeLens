// One place for every call to the MergeLens API.
// Paths are relative ("/api/..."), so the same code works behind the Vite proxy and Vercel.

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new ApiError(response.status, `GET ${path} failed with ${response.status}`)
  }
  return (await response.json()) as T
}

export interface HealthResponse {
  status: 'ok'
  service: string
  version: string
  environment: string
}

export const getHealth = () => apiGet<HealthResponse>('/health')
