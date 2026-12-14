import { LoaderCircle } from 'lucide-react'

// One way to say "still loading". role="status" lets screen readers announce it.
export function LoadingState({ label }: { label: string }) {
  return (
    <p role="status" className="text-muted-foreground flex items-center gap-2 text-sm">
      <LoaderCircle className="size-4 animate-spin" aria-hidden />
      {label}
    </p>
  )
}
