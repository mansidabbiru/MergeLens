import { PageHeader } from '@/components/layout/PageHeader'

export function HistoryPage() {
  return (
    <>
      <PageHeader title="History" description="Every analysis you have run." />
      <p className="text-muted-foreground text-sm">Your past analyses will be listed here.</p>
    </>
  )
}
