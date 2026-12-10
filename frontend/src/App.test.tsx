import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'

const USER = { id: 1, login: 'octo-mansi', name: 'Mansi', avatar_url: null }
const HEALTH = { status: 'ok', service: 'MergeLens', version: '0.1.0', environment: 'test' }

// A fake backend: answers each URL the way the real API would.
function fakeApi(signedIn: boolean) {
  return vi.fn(async (url: string) => {
    if (url === '/api/auth/me') {
      return signedIn
        ? Response.json(USER)
        : Response.json(
            { error: { code: 'unauthorized', message: 'Please sign in', details: {} } },
            { status: 401 },
          )
    }
    if (url === '/api/health') return Response.json(HEALTH)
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

describe('App shell', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('sends signed-out visitors to the login page', async () => {
    vi.stubGlobal('fetch', fakeApi(false))
    renderAt('/')

    const link = await screen.findByRole('link', { name: 'Sign in with GitHub' })
    expect(link).toHaveAttribute('href', '/api/auth/github/login')
  })

  it('shows the dashboard and the user when signed in', async () => {
    vi.stubGlobal('fetch', fakeApi(true))
    renderAt('/')

    expect(await screen.findByRole('heading', { name: 'Overview' })).toBeInTheDocument()
    expect(screen.getByText('@octo-mansi')).toBeInTheDocument()
    expect(await screen.findByText(/API online/)).toBeInTheDocument()
  })

  it('explains a failed sign-in', async () => {
    vi.stubGlobal('fetch', fakeApi(false))
    renderAt('/login?error=invalid_state')

    expect(await screen.findByRole('alert')).toHaveTextContent('expired')
  })

  it('shows a not-found page for unknown routes', async () => {
    vi.stubGlobal('fetch', fakeApi(true))
    renderAt('/nope')

    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})
