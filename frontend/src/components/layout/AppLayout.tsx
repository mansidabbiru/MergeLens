import { Outlet } from 'react-router'

import { Sidebar } from './Sidebar'

// The frame every signed-in page shares: sidebar on the left, page content on the right.
export function AppLayout() {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-6xl p-8">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
