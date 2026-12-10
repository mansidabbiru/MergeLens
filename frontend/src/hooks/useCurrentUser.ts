import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'

import { getMe, logout } from '@/lib/api'

// TanStack Query fetches /auth/me once, caches the answer under the key ['me'], and shares
// it with every component that calls this hook. No useEffect, no prop drilling.
export function useCurrentUser() {
  return useQuery({ queryKey: ['me'], queryFn: getMe, retry: false, staleTime: 5 * 60_000 })
}

export function useLogout() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: logout,
    onSettled: () => {
      queryClient.clear() // forget everything cached for this user
      navigate('/login', { replace: true })
    },
  })
}
