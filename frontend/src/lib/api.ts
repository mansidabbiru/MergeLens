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

export interface Page<T> {
  items: T[]
  total: number
  page: number
  per_page: number
}

export interface Repository {
  id: number
  full_name: string
  owner: string
  name: string
  private: boolean
  default_branch: string
  html_url: string
  synced_at: string | null
}

export interface RepositoryPage extends Page<Repository> {
  install_url: string | null
}

export interface RepositoryDetail extends Repository {
  pr_count: number
  open_pr_count: number
}

export type RiskCategory = 'low' | 'medium' | 'high' | 'critical'

export interface LatestAnalysis {
  id: number
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  risk_score: number | null
  risk_category: RiskCategory | null
}

export type PrState = 'open' | 'closed' | 'merged' | 'all'

export interface PullRequestSummary {
  id: number
  number: number
  title: string
  author_login: string
  state: 'open' | 'closed' | 'merged'
  head_branch: string
  base_branch: string
  html_url: string
  github_updated_at: string
  latest_analysis: LatestAnalysis | null
}

function query(params: Record<string, string | number | boolean | undefined>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== false) search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const getHealth = () => apiGet<HealthResponse>('/health')
export const getMe = () => apiGet<User>('/auth/me')
export const logout = () => apiPost<void>('/auth/logout')

export const listRepositories = (page: number, refresh = false) =>
  apiGet<RepositoryPage>(`/repositories${query({ page, refresh })}`)

export const getRepository = (repoId: number) => apiGet<RepositoryDetail>(`/repositories/${repoId}`)

export const listPullRequests = (repoId: number, state: PrState, page: number, refresh = false) =>
  apiGet<Page<PullRequestSummary>>(
    `/repositories/${repoId}/pull-requests${query({ state, page, refresh })}`,
  )

// A plain link, not fetch: the browser must really navigate to GitHub and back.
export const GITHUB_LOGIN_URL = '/api/auth/github/login'
