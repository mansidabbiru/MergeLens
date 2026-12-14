import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'

const USER = { id: 1, login: 'octo-mansi', name: 'Mansi', avatar_url: null }
const HEALTH = { status: 'ok', service: 'MergeLens', version: '0.1.0', environment: 'test' }
const CATEGORIES = ['low', 'medium', 'high', 'critical'] as const

function item(
  id: number,
  number: number,
  status: string,
  score: number | null,
  risk: string | null,
) {
  return {
    id,
    pull_request_id: 100 + number,
    head_sha: 'abcdef1234567890abcdef1234567890abcdef12',
    status,
    stage: null,
    risk_score: score,
    risk_category: risk,
    scoring_version: score === null ? null : '1.0.0',
    error_message: status === 'failed' ? 'GitHub did not answer in time.' : null,
    created_at: new Date().toISOString(),
    started_at: null,
    finished_at: null,
    repository_id: 7,
    repository_full_name: 'octo-mansi/mergelens-demo',
    pr_number: number,
    pr_title: `Scenario ${number}`,
  }
}

const ITEMS = [
  item(4, 3, 'failed', null, null),
  item(3, 3, 'succeeded', 41, 'medium'),
  item(2, 2, 'succeeded', 33, 'medium'),
  item(1, 1, 'succeeded', 7, 'low'),
]

const EMPTY_OVERVIEW = {
  pull_requests_analyzed: 0,
  analyses_run: 0,
  average_score: null,
  high_or_critical: 0,
  distribution: CATEGORIES.map((category) => ({ category, count: 0 })),
  recent: [],
  top_files: [],
}

const OVERVIEW = {
  pull_requests_analyzed: 3,
  analyses_run: 4,
  average_score: 27,
  high_or_critical: 0,
  distribution: [
    { category: 'low', count: 1 },
    { category: 'medium', count: 2 },
    { category: 'high', count: 0 },
    { category: 'critical', count: 0 },
  ],
  recent: ITEMS,
  top_files: [
    {
      repository_full_name: 'octo-mansi/mergelens-demo',
      path: 'shop/payment.py',
      pull_requests: 3,
      highest_score: 41,
    },
  ],
}

// A fake backend. `analyses` is every analysis; /api/analyses filters it like the real one.
function fakeApi({ analyses = ITEMS, overview = OVERVIEW as object, failOverview = false } = {}) {
  return vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost')
    if (url.pathname === '/api/auth/me') return Response.json(USER)
    if (url.pathname === '/api/health') return Response.json(HEALTH)
    if (url.pathname === '/api/overview') {
      return failOverview
        ? Response.json(
            { error: { code: 'internal_error', message: 'The database is down.', details: {} } },
            { status: 503 },
          )
        : Response.json(overview)
    }
    if (url.pathname === '/api/analyses') {
      const status = url.searchParams.get('status')
      const risk = url.searchParams.get('risk')
      const items = analyses.filter(
        (a) => (!status || a.status === status) && (!risk || a.risk_category === risk),
      )
      return Response.json({ items, total: items.length, page: 1, per_page: 20 })
    }
    return new Response(null, { status: 404 })
  })
}

function renderAt(path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Overview', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the numbers, the distribution, top files and recent runs', async () => {
    vi.stubGlobal('fetch', fakeApi())
    renderAt('/')

    const analyzed = await screen.findByText('Pull requests analyzed')
    expect(analyzed.parentElement).toHaveTextContent('3')
    expect(screen.getByText('Average risk score').parentElement).toHaveTextContent('27.0')

    // The chart's numbers are also in a table for screen readers.
    const table = screen.getByRole('table', { name: 'Pull requests by risk level' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((r) => r.textContent)).toEqual([
      'Low (0–30)1',
      'Medium (31–60)2',
      'High (61–80)0',
      'Critical (81–100)0',
    ])

    expect(screen.getByText('shop/payment.py')).toBeInTheDocument()
    expect(screen.getByText('3 PRs · max 41')).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: '#3 Scenario 3' })[0]).toHaveAttribute(
      'href',
      '/pull-requests/103',
    )
    expect(screen.getByText('GitHub did not answer in time.')).toBeInTheDocument()
    expect(screen.getByText('41 · medium')).toBeInTheDocument()
  })

  it('tells a brand-new user what to do first', async () => {
    vi.stubGlobal('fetch', fakeApi({ overview: EMPTY_OVERVIEW }))
    renderAt('/')

    expect(await screen.findByText('No analyses yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Choose a repository' })).toHaveAttribute(
      'href',
      '/repositories',
    )
    expect(screen.queryByText('Pull requests analyzed')).not.toBeInTheDocument()
  })

  it('shows the error and lets you try again', async () => {
    const api = fakeApi({ failOverview: true })
    vi.stubGlobal('fetch', api)
    renderAt('/')

    expect(await screen.findByRole('alert')).toHaveTextContent('The database is down.')
    const calls = () => api.mock.calls.filter(([u]) => u === '/api/overview').length
    const before = calls()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await vi.waitFor(() => expect(calls()).toBe(before + 1))
  })
})

describe('History', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists every analysis and filters by status and risk', async () => {
    vi.stubGlobal('fetch', fakeApi())
    renderAt('/history')

    expect(await screen.findAllByRole('link', { name: /Scenario/ })).toHaveLength(4)

    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'failed' } })
    await vi.waitFor(() =>
      expect(screen.getAllByRole('link', { name: /Scenario/ })).toHaveLength(1),
    )
    expect(screen.getByText('GitHub did not answer in time.')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Status'), { target: { value: '' } })
    fireEvent.change(screen.getByLabelText('Risk'), { target: { value: 'critical' } })
    expect(await screen.findByText('No analyses match these filters')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
    await vi.waitFor(() =>
      expect(screen.getAllByRole('link', { name: /Scenario/ })).toHaveLength(4),
    )
  })

  it('explains the page to a new user', async () => {
    vi.stubGlobal('fetch', fakeApi({ analyses: [] }))
    renderAt('/history')

    expect(await screen.findByText('Nothing analyzed yet')).toBeInTheDocument()
    expect(screen.queryByLabelText('Status')).not.toBeInTheDocument()
  })
})
