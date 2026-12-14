import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

interface EmptyStateProps {
  icon: LucideIcon
  title: string
  description: string
  action?: ReactNode
}

// What a page shows when there is nothing yet: what this place is for and the next step.
export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <Card>
      <CardHeader className="items-start gap-3">
        <Icon className="text-muted-foreground size-6" aria-hidden />
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
        {action && <div className="mt-2">{action}</div>}
      </CardHeader>
    </Card>
  )
}
