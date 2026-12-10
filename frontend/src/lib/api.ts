// One place for every call to the MergeLens API.
// Paths are relative ("/api/..."), so the same code works behind the Vite proxy and Vercel.

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

async function request<T>(method: 'GET' | 'POST', path: string): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    credentials: 'include', // send the session cookie
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    // Our backend always answers {"error": {"code", "message", "details"}} on failure.
    const body = await response.json().catch(() => null)
    const code: string = body?.error?.code ?? 'unknown_error'
    const message: string = body?.error?.message ?? `${method} ${path} failed (${response.status})`
    throw new ApiError(response.status, code, message)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const apiGet = <T>(path: string) => request<T>('GET', path)
export const apiPost = <T>(path: string) => request<T>('POST', path)

export interface HealthResponse {
  status: 'ok'
  service: string
  version: string
  environment: string
}

export interface User {
  id: number
  login: string
  name: string | null
  avatar_url: string | null
}

export const getHealth = () => apiGet<HealthResponse>('/health')
export const getMe = () => apiGet<User>('/auth/me')
export const logout = () => apiPost<void>('/auth/logout')

// A plain link, not fetch: the browser must really navigate to GitHub and back.
export const GITHUB_LOGIN_URL = '/api/auth/github/login'
