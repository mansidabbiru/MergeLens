import { LogOut } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useCurrentUser, useLogout } from '@/hooks/useCurrentUser'

export function UserMenu() {
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  if (!user) return null

  return (
    <div className="flex items-center gap-3 border-t px-4 py-3">
      {user.avatar_url && (
        <img src={user.avatar_url} alt="" className="size-8 rounded-full" />
      )}
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium">{user.name ?? user.login}</p>
        <p className="text-muted-foreground truncate text-xs">@{user.login}</p>
      </div>
      <Button
        variant="ghost"
        size="icon"
        aria-label="Sign out"
        onClick={() => logout.mutate()}
        disabled={logout.isPending}
      >
        <LogOut />
      </Button>
    </div>
  )
}
