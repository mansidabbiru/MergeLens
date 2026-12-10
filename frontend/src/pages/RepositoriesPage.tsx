import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/button'

export function RepositoriesPage() {
  return (
    <>
      <PageHeader
        title="Repositories"
        description="Repositories where the MergeLens GitHub App is installed."
        actions={<Button disabled>Connect GitHub</Button>}
      />
      <p className="text-muted-foreground text-sm">GitHub login arrives on Day 3.</p>
    </>
  )
}
