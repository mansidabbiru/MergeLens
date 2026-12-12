import { Route, Routes } from 'react-router'

import { AppLayout } from '@/components/layout/AppLayout'
import { RequireAuth } from '@/components/RequireAuth'
import { HistoryPage } from '@/pages/HistoryPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { PullRequestPage } from '@/pages/PullRequestPage'
import { RepositoriesPage } from '@/pages/RepositoriesPage'
import { RepositoryPage } from '@/pages/RepositoryPage'

export default function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<OverviewPage />} />
          <Route path="repositories" element={<RepositoriesPage />} />
          <Route path="repositories/:repoId" element={<RepositoryPage />} />
          <Route path="pull-requests/:prId" element={<PullRequestPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
