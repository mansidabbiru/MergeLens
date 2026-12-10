import { ChevronLeft, ChevronRight } from 'lucide-react'

import { Button } from '@/components/ui/button'

interface PagerProps {
  page: number
  perPage: number
  total: number
  onChange: (page: number) => void
}

// "Page 2 of 5" with previous and next buttons. Hidden when everything fits on one page.
export function Pager({ page, perPage, total, onChange }: PagerProps) {
  const pages = Math.max(1, Math.ceil(total / perPage))
  if (pages === 1) return null
  return (
    <nav aria-label="Pagination" className="mt-4 flex items-center justify-end gap-2 text-sm">
      <span className="text-muted-foreground mr-2">
        Page {page} of {pages}
      </span>
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft aria-hidden /> Previous
      </Button>
      <Button
        variant="outline"
        size="sm"
        disabled={page >= pages}
        onClick={() => onChange(page + 1)}
      >
        Next <ChevronRight aria-hidden />
      </Button>
    </nav>
  )
}
