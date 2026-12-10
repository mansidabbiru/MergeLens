import { ApiStatus } from '@/components/ApiStatus'
import { PageHeader } from '@/components/layout/PageHeader'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

const stats = [
  { label: 'Pull requests analyzed', value: '-' },
  { label: 'Average risk score', value: '-' },
  { label: 'High or critical', value: '-' },
]

export function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your pull request risk at a glance."
        actions={<ApiStatus />}
      />
      <div className="grid gap-4 sm:grid-cols-3">
        {stats.map((stat) => (
          <Card key={stat.label}>
            <CardHeader>
              <CardDescription>{stat.label}</CardDescription>
              <CardTitle className="text-3xl">{stat.value}</CardTitle>
            </CardHeader>
          </Card>
        ))}
      </div>
      <Card className="mt-6">
        <CardHeader>
          <CardTitle>No analyses yet</CardTitle>
          <CardDescription>
            Connect GitHub and pick a pull request to see its first risk report here.
          </CardDescription>
        </CardHeader>
        <CardContent />
      </Card>
    </>
  )
}
