import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/button'

export function RepositoriesPage() {
  return (
    <>
      <PageHeader
        title="Repositories"
        description="Repositories where the MergeLens GitHub App is installed."
        actions={<Button disabled>Install on more repositories</Button>}
      />
      <p className="text-muted-foreground text-sm">Your repositories arrive on Day 4.</p>
    </>
  )
}
