import { ScanSearch } from 'lucide-react'
import { Navigate, useSearchParams } from 'react-router'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useCurrentUser } from '@/hooks/useCurrentUser'
import { GITHUB_LOGIN_URL } from '@/lib/api'

const ERROR_MESSAGES: Record<string, string> = {
  access_denied: 'Sign-in was cancelled on GitHub.',
  invalid_state: 'That sign-in link expired or was not started here. Please try again.',
  github_rejected: 'GitHub did not accept the sign-in. Please try again.',
}

export function LoginPage() {
  const [params] = useSearchParams()
  const { data: user } = useCurrentUser()
  const error = params.get('error')

  if (user) return <Navigate to="/" replace />

  return (
    <div className="bg-background flex min-h-screen items-center justify-center p-6">
      <Card className="w-full max-w-sm">
        <CardHeader className="items-center text-center">
          <ScanSearch className="text-primary mx-auto size-10" aria-hidden />
          <CardTitle className="text-2xl">MergeLens</CardTitle>
          <CardDescription>Know the impact before you merge.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {error && (
            <p role="alert" className="text-destructive text-sm">
              {ERROR_MESSAGES[error] ?? 'Sign-in failed. Please try again.'}
            </p>
          )}
          <Button asChild size="lg">
            <a href={GITHUB_LOGIN_URL}>Sign in with GitHub</a>
          </Button>
          <p className="text-muted-foreground text-center text-xs">
            MergeLens only reads the repositories you choose. It never writes to them.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
