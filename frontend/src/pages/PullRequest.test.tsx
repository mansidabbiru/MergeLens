import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { createQueryClient } from '@/lib/queryClient'

const USER = { id: 1, login: 'octo-mansi', name: 'Mansi', avatar_url: null }
const SHA = 'a1b2c3d' + '0'.repeat(33)

const PR = {
  id: 3,
  number: 3,
  title: 'Add order export',
  author_login: 'octo-mansi',
  state: 'open',
  head_branch: 'scenario-3-order-export',
  base_branch: 'main',
  html_url: 'https://github.com/octo-mansi/mergelens-demo/pull/3',
  github_updated_at: new Date().toISOString(),
  latest_analysis: null,
  repository: {
    id: 7,
    full_name: 'octo-mansi/mergelens-demo',
    owner: 'octo-mansi',
    name: 'mergelens-demo',
    private: false,
    default_branch: 'main',
    html_url: 'https://github.com/octo-mansi/mergelens-demo',
    synced_at: null,
  },
  head_sha: SHA,
  additions: 22,
  deletions: 0,
  changed_files_count: 1,
  github_created_at: new Date().toISOString(),
}

const factor = (key: string, weight: number, score: number, available = true) => ({
  key,
  weight,
  score,
  points: weight * score,
  available,
  detail: `${key} detail`,
  raw: {},
})

const base = {
  id: 11,
  pull_request_id: 3,
  head_sha: SHA,
  stage: null,
  risk_score: null,
  risk_category: null,
  scoring_version: null,
  error_message: null,
  created_at: new Date().toISOString(),
  started_at: null,
  finished_at: null,
  partial: false,
  factors: [],
  scan_error: null,
  scan_warnings: [],
  changed_files: [],
  dependency_edges: [],
  findings: [],
  summary: null,
  ai_status: null,
  ai_message: null,
  recommendations: [],
}

const RUNNING = { ...base, status: 'running', stage: 'downloading' }

const SUCCEEDED = {
  ...base,
  status: 'succeeded',
  risk_score: 41,
  risk_category: 'medium',
  scoring_version: '1.0.0',
  finished_at: new Date().toISOString(),
  factors: [
    factor('changed_files', 0.15, 5),
    factor('dependencies', 0.25, 0),
    factor('complexity', 0.2, 0),
    factor('static_analysis', 0.25, 100),
    factor('tests', 0.15, 100),
  ],
  changed_files: [
    {
      path: 'shop/reports.py',
      change_type: 'added',
      language: 'python',
      additions: 22,
      deletions: 0,
      parse_status: 'parsed',
      max_complexity: 3,
      functions_changed: 3,
      test_match: 'no_test_found',
      matched_test_path: null,
    },
  ],
  dependency_edges: [
    {
      changed_path: 'shop/reports.py',
      dependent_path: 'shop/admin.py',
      relation: 'direct',
      depth: 1,
      evidence: 'shop/admin.py:2',
    },
  ],
  findings: [
    {
      rule_id: 'mergelens.eval-exec',
      severity: 'error',
      message: 'eval/exec runs a string as Python code.',
      path: 'shop/reports.py',
      start_line: 17,
      end_line: 17,
      evidence: 'return [row for row in rows if eval(expression)]',
      fingerprint: 'f'.repeat(64),
    },
  ],
  ai_status: 'ok',
  summary: 'Adds an admin order export with four risky patterns.',
  recommendations: [
    {
      kind: 'risk_explanation',
      title: 'User input reaches eval',
      body: 'The filter expression may run arbitrary code.',
      basis: 'evidence',
      evidence_refs: [{ id: 'F1', label: 'eval-exec at shop/reports.py:17' }],
    },
    {
      kind: 'suggested_test',
      title: 'Test the export filter',
      body: 'Add a test with a malicious expression.',
      basis: 'suggestion',
      evidence_refs: [],
    },
  ],
}

// A fake backend. `analyses` are the answers to GET /api/analyses/11, one per poll; the
// last one repeats.
function fakeApi({ latest = null as object | null, analyses = [SUCCEEDED] as object[] } = {}) {
  const queue = [...analyses]
  const calls: string[] = []
  const fetchMock = vi.fn(async (input: string, init?: RequestInit) => {
    const url = new URL(input, 'http://localhost')
    calls.push(`${init?.method ?? 'GET'} ${url.pathname}`)
    if (url.pathname === '/api/auth/me') return Response.json(USER)
    if (url.pathname === '/api/pull-requests/3')
      return Response.json({ ...PR, latest_analysis: latest })
    if (url.pathname === '/api/pull-requests/3/analyses' && init?.method === 'POST') {
      return Response.json({ ...base, status: 'queued', stage: 'queued' }, { status: 202 })
    }
    if (url.pathname === '/api/analyses/11') {
      return Response.json(queue.length > 1 ? queue.shift() : queue[0])
    }
    return new Response(null, { status: 404 })
  })
  return { fetchMock, calls }
}

function renderAt(path: string) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('PR Analysis page', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('starts an analysis, shows its progress, then the report', async () => {
    const api = fakeApi({ analyses: [RUNNING, SUCCEEDED] })
    vi.stubGlobal('fetch', api.fetchMock)
    renderAt('/pull-requests/3')

    expect(await screen.findByText(/has not been analyzed yet/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Analyze' }))

    // First poll: still running. The page polls again every 2 seconds.
    expect(await screen.findByText(/Analyzing… downloading/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Analyzing…' })).toBeDisabled()

    expect(await screen.findByLabelText('Risk score', {}, { timeout: 5000 })).toHaveTextContent(
      '41',
    )
    expect(screen.getByText('medium risk')).toBeInTheDocument()
    expect(screen.queryByText('Partial data')).not.toBeInTheDocument()
    expect(api.calls).toContain('POST /api/pull-requests/3/analyses')

    // The breakdown: one meter per factor, its points adding up to the total.
    expect(screen.getAllByRole('meter')).toHaveLength(5)
    expect(screen.getByRole('meter', { name: 'Security findings' })).toHaveAttribute(
      'aria-valuenow',
      '100',
    )

    const finding = screen.getByText('eval-exec').closest('article') as HTMLElement
    expect(within(finding).getByText('shop/reports.py:17')).toBeInTheDocument()
    expect(within(finding).getByText(/eval\(expression\)/)).toBeInTheDocument()
    // The graph's file list: click a file to see why it is there.
    fireEvent.click(screen.getByRole('button', { name: 'shop/admin.py' }))
    const why = screen.getByRole('region', { name: 'Why this file' })
    expect(within(why).getByText('Imports shop/reports.py (line 2).')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'shop/reports.py' }))
    expect(
      within(screen.getByRole('region', { name: 'Why this file' })).getByText(
        'error: eval-exec on line 17',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('No test found')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Analyze again' })).toBeEnabled()

    // The AI review: evidence items cite our findings; suggestions are marked as such.
    expect(screen.getByText(/four risky patterns/)).toBeInTheDocument()
    const cited = screen.getByText('User input reaches eval').closest('li') as HTMLElement
    expect(within(cited).getByText('Evidence')).toBeInTheDocument()
    expect(within(cited).getByText('eval-exec at shop/reports.py:17')).toBeInTheDocument()
    const idea = screen.getByText('Test the export filter').closest('li') as HTMLElement
    expect(within(idea).getByText('Suggestion')).toBeInTheDocument()
  }, 10000)

  it('still shows the report when the AI is unavailable', async () => {
    const noAi = {
      ...SUCCEEDED,
      ai_status: 'unavailable',
      ai_message: 'AI review is off: no Gemini API key is set on the server.',
      summary: null,
      recommendations: [],
    }
    vi.stubGlobal('fetch', fakeApi({ latest: { id: 11 }, analyses: [noAi] }).fetchMock)
    renderAt('/pull-requests/3')

    expect(await screen.findByText(/AI unavailable\. AI review is off/)).toBeInTheDocument()
    expect(screen.getByLabelText('Risk score')).toHaveTextContent('41')
    expect(screen.getByText('eval-exec')).toBeInTheDocument()
  })

  it('shows why an analysis failed', async () => {
    const failed = { ...base, status: 'failed', error_message: 'The repository archive is damaged' }
    vi.stubGlobal('fetch', fakeApi({ latest: { id: 11 }, analyses: [failed] }).fetchMock)
    renderAt('/pull-requests/3')

    expect(await screen.findByRole('alert')).toHaveTextContent('The repository archive is damaged')
    expect(screen.getByRole('button', { name: 'Analyze again' })).toBeEnabled()
  })

  it('flags partial data and an outdated analysis', async () => {
    const old = { ...SUCCEEDED, head_sha: 'b'.repeat(40), partial: true, scan_error: 'timed out' }
    vi.stubGlobal('fetch', fakeApi({ latest: { id: 11 }, analyses: [old] }).fetchMock)
    renderAt('/pull-requests/3')

    expect(await screen.findByText('Partial data')).toBeInTheDocument()
    expect(screen.getByText(/New commits were pushed/)).toBeInTheDocument()
    expect(screen.getByText('Security scan: timed out')).toBeInTheDocument()
  })
})
