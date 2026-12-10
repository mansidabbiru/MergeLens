import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { createQueryClient } from '@/lib/queryClient'

const USER = { id: 1, login: 'octo-mansi', name: 'Mansi', avatar_url: null }
const REPO = {
  id: 7,
  full_name: 'octo-mansi/mergelens-demo',
  owner: 'octo-mansi',
  name: 'mergelens-demo',
  private: false,
  default_branch: 'main',
  html_url: 'https://github.com/octo-mansi/mergelens-demo',
  synced_at: null,
}

function pr(number: number, state: string, analysis: object | null = null) {
  return {
    id: number,
    number,
    title: `Scenario ${number}`,
    author_login: 'octo-mansi',
    state,
    head_branch: `scenario-${number}`,
    base_branch: 'main',
    html_url: `https://github.com/octo-mansi/mergelens-demo/pull/${number}`,
    github_updated_at: new Date().toISOString(),
    latest_analysis: analysis,
  }
}

const PRS = [
  pr(3, 'open', { id: 1, status: 'succeeded', risk_score: 72, risk_category: 'high' }),
  pr(2, 'open'),
  pr(1, 'merged'),
]

const page = <T,>(items: T[], extra: object = {}) => ({
  items,
  total: items.length,
  page: 1,
  per_page: 20,
  ...extra,
})

const unauthorized = () =>
  Response.json(
    { error: { code: 'unauthorized', message: 'Please sign in', details: {} } },
    { status: 401 },
  )

// A fake backend. `repos` is what /repositories returns; `revoked` makes it answer 401.
function fakeApi({ repos = [REPO], revoked = false } = {}) {
  let signedIn = true
  return vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost')
    if (url.pathname === '/api/auth/me') return signedIn ? Response.json(USER) : unauthorized()
    if (url.pathname === '/api/repositories') {
      if (revoked) {
        signedIn = false // like the backend: a revoked token ends the session
        return unauthorized()
      }
      return Response.json(
        page(repos, { install_url: 'https://github.com/apps/mergelens/installations/new' }),
      )
    }
    if (url.pathname === '/api/repositories/7') {
      return Response.json({ ...REPO, pr_count: 3, open_pr_count: 2 })
    }
    if (url.pathname === '/api/repositories/7/pull-requests') {
      const state = url.searchParams.get('state')
      return Response.json(page(state === 'all' ? PRS : PRS.filter((p) => p.state === state)))
    }
    return new Response(null, { status: 404 })
  })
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

describe('Repositories', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists the installed repositories with an install link', async () => {
    vi.stubGlobal('fetch', fakeApi())
    renderAt('/repositories')

    const link = await screen.findByRole('link', { name: 'octo-mansi/mergelens-demo' })
    expect(link).toHaveAttribute('href', '/repositories/7')
    expect(screen.getByRole('link', { name: /Install on more repositories/ })).toHaveAttribute(
      'href',
      'https://github.com/apps/mergelens/installations/new',
    )
  })

  it('explains what to do when nothing is installed', async () => {
    vi.stubGlobal('fetch', fakeApi({ repos: [] }))
    renderAt('/repositories')

    expect(await screen.findByText(/not installed on any repository yet/)).toBeInTheDocument()
  })

  it('shows open pull requests with their risk, and filters by state', async () => {
    vi.stubGlobal('fetch', fakeApi())
    renderAt('/repositories/7')

    expect(await screen.findByText('Scenario 3')).toBeInTheDocument()
    expect(screen.getByText('72 · high')).toBeInTheDocument()
    expect(screen.getByText('Not analyzed')).toBeInTheDocument()
    expect(screen.queryByText('Scenario 1')).not.toBeInTheDocument()
    expect(await screen.findByText('2 open of 3 pull requests')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('tab', { name: 'Merged' }))

    expect(await screen.findByText('Scenario 1')).toBeInTheDocument()
    expect(screen.queryByText('Scenario 3')).not.toBeInTheDocument()
  })

  it('sends the user to sign in when GitHub access was revoked', async () => {
    vi.stubGlobal('fetch', fakeApi({ revoked: true }))
    renderAt('/repositories')

    expect(await screen.findByRole('link', { name: 'Sign in with GitHub' })).toBeInTheDocument()
  })
})
