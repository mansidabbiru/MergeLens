import { lazy, Suspense } from 'react'
import { Outlet, Route, Routes } from 'react-router'

import { AppLayout } from '@/components/layout/AppLayout'
import { LoadingState } from '@/components/LoadingState'
import { RequireAuth } from '@/components/RequireAuth'
import { HistoryPage } from '@/pages/HistoryPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { RepositoriesPage } from '@/pages/RepositoriesPage'
import { RepositoryPage } from '@/pages/RepositoryPage'

// The chart (Recharts) and the graph (React Flow) are large, so their pages load on first
// visit instead of with the rest of the app.
const OverviewPage = lazy(() =>
  import('@/pages/OverviewPage').then((m) => ({ default: m.OverviewPage })),
)
const PullRequestPage = lazy(() =>
  import('@/pages/PullRequestPage').then((m) => ({ default: m.PullRequestPage })),
)

function PageSuspense() {
  return (
    <Suspense fallback={<LoadingState label="Loading…" />}>
      <Outlet />
    </Suspense>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route element={<PageSuspense />}>
            <Route index element={<OverviewPage />} />
            <Route path="repositories" element={<RepositoriesPage />} />
            <Route path="repositories/:repoId" element={<RepositoryPage />} />
            <Route path="pull-requests/:prId" element={<PullRequestPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Route>
    </Routes>
  )
}
