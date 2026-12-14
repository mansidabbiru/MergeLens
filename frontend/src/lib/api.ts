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

export type AnalysisStatus = 'queued' | 'running' | 'succeeded' | 'failed'

export interface LatestAnalysis {
  id: number
  status: AnalysisStatus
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

export interface PullRequestDetail extends PullRequestSummary {
  repository: Repository
  head_sha: string
  additions: number
  deletions: number
  changed_files_count: number
  github_created_at: string
}

// --- Analyses (Day 8 endpoints) ---

export type FactorKey =
  | 'changed_files'
  | 'dependencies'
  | 'complexity'
  | 'static_analysis'
  | 'tests'

export interface Factor {
  key: FactorKey
  weight: number // 0.15 = 15% of the total
  score: number // 0-100 before weighting
  points: number // weight x score: what it adds to the total
  available: boolean // false = no data, scored 50
  detail: string
  raw: Record<string, unknown>
}

export interface AnalysisSummary {
  id: number
  pull_request_id: number
  head_sha: string
  status: AnalysisStatus
  stage: string | null
  risk_score: number | null
  risk_category: RiskCategory | null
  scoring_version: string | null
  error_message: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export type TestMatch = 'test_changed' | 'test_exists' | 'no_test_found' | 'not_applicable'
export type Severity = 'error' | 'warning' | 'info'

export interface ChangedFile {
  path: string
  change_type: 'added' | 'modified' | 'removed' | 'renamed'
  language: string | null
  additions: number
  deletions: number
  parse_status: 'parsed' | 'partial' | 'unsupported' | 'skipped'
  max_complexity: number | null
  functions_changed: number
  test_match: TestMatch
  matched_test_path: string | null
}

export interface DependencyEdge {
  changed_path: string
  dependent_path: string
  relation: 'direct' | 'indirect' | 'name_match'
  depth: number
  evidence: string | null // "app/checkout.py:1 -> app/orders.py:3"
}

export interface Finding {
  rule_id: string
  severity: Severity
  message: string
  path: string
  start_line: number
  end_line: number
  evidence: string | null
  fingerprint: string
}

export type RecommendationKind =
  | 'risk_explanation'
  | 'affected_module'
  | 'suggested_test'
  | 'review_action'

export interface Recommendation {
  kind: RecommendationKind
  title: string
  body: string
  basis: 'evidence' | 'suggestion' // evidence cites our own findings; suggestion is the AI's idea
  evidence_refs: { id: string; label: string }[] | null
}

export type AiStatus = 'ok' | 'unavailable' | 'rate_limited' | 'failed'

export interface AnalysisDetail extends AnalysisSummary {
  partial: boolean
  factors: Factor[]
  scan_error: string | null
  scan_warnings: string[]
  changed_files: ChangedFile[]
  dependency_edges: DependencyEdge[]
  findings: Finding[]
  summary: string | null
  ai_status: AiStatus | null
  ai_message: string | null // why there is no AI review, in plain words
  recommendations: Recommendation[]
}

// --- Overview and History (Day 12) ---

export interface HistoryItem extends AnalysisSummary {
  repository_id: number
  repository_full_name: string
  pr_number: number
  pr_title: string
}

export interface RiskCount {
  category: RiskCategory
  count: number
}

export interface FileCount {
  repository_full_name: string
  path: string
  pull_requests: number // how many analyzed PRs changed it
  highest_score: number
}

// Counts use each PR's newest successful analysis, so re-runs never count a PR twice.
export interface Overview {
  pull_requests_analyzed: number
  analyses_run: number
  average_score: number | null
  high_or_critical: number
  distribution: RiskCount[] // low to critical, zeros included
  recent: HistoryItem[]
  top_files: FileCount[]
}

export interface HistoryFilters {
  status?: AnalysisStatus
  risk?: RiskCategory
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

export const getPullRequest = (prId: number) => apiGet<PullRequestDetail>(`/pull-requests/${prId}`)

export const startAnalysis = (prId: number) =>
  apiPost<AnalysisSummary>(`/pull-requests/${prId}/analyses`)

export const getAnalysis = (analysisId: number) => apiGet<AnalysisDetail>(`/analyses/${analysisId}`)

export const getOverview = () => apiGet<Overview>('/overview')

export const listAnalyses = (page: number, filters: HistoryFilters = {}) =>
  apiGet<Page<HistoryItem>>(`/analyses${query({ page, ...filters })}`)

// A plain link, not fetch: the browser must really navigate to GitHub and back.
export const GITHUB_LOGIN_URL = '/api/auth/github/login'
