import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

describe('App shell', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the sidebar and the Overview page', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ status: 'ok', service: 'MergeLens', version: '0.1.0', environment: 'test' }),
        ),
      ),
    )
    renderAt('/')

    expect(screen.getByText('MergeLens')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Overview' })).toBeInTheDocument()
    expect(await screen.findByText(/API online/)).toBeInTheDocument()
  })

  it('shows a not-found page for unknown routes', () => {
    vi.stubGlobal('fetch', vi.fn())
    renderAt('/nope')

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})
