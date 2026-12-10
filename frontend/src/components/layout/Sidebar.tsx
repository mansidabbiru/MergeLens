import { FolderGit2, History, LayoutDashboard, ScanSearch } from 'lucide-react'
import { NavLink } from 'react-router'

import { cn } from '@/lib/utils'

const navItems = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/repositories', label: 'Repositories', icon: FolderGit2 },
  { to: '/history', label: 'History', icon: History },
]

export function Sidebar() {
  return (
    <aside className="bg-sidebar flex w-60 shrink-0 flex-col border-r">
      <div className="flex h-16 items-center gap-2 border-b px-5">
        <ScanSearch className="text-primary size-6" aria-hidden />
        <span className="text-lg font-semibold tracking-tight">MergeLens</span>
      </div>
      <nav aria-label="Main" className="flex flex-1 flex-col gap-1 p-3">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-accent text-accent-foreground'
                  : 'text-muted-foreground hover:bg-muted hover:text-foreground',
              )
            }
          >
            <Icon className="size-4" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
      <p className="text-muted-foreground border-t px-5 py-4 text-xs">
        Know the impact before you merge.
      </p>
    </aside>
  )
}
