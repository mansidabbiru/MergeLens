import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { Finding } from '@/lib/api'
import { cn } from '@/lib/utils'

import { SEVERITY_STYLE } from './riskStyle'

// Semgrep matches on the lines this PR changed: each one with its rule and the code it
// matched, never presented as a confirmed bug.
export function Findings({ findings, warnings }: { findings: Finding[]; warnings: string[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Security findings ({findings.length})</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {findings.length === 0 && (
          <p className="text-muted-foreground text-sm">
            No security rule matched the changed lines.
          </p>
        )}
        {findings.map((finding) => (
          <article key={finding.fingerprint} className="rounded-md border p-3 text-sm">
            <header className="flex flex-wrap items-center gap-2">
              <Badge
                className={cn('border-transparent uppercase', SEVERITY_STYLE[finding.severity])}
              >
                {finding.severity}
              </Badge>
              <span className="font-medium">{finding.rule_id.replace('mergelens.', '')}</span>
              <span className="text-muted-foreground font-mono text-xs">
                {finding.path}:{finding.start_line}
              </span>
            </header>
            <p className="mt-2">{finding.message}</p>
            {finding.evidence && (
              <pre className="bg-muted mt-2 overflow-x-auto rounded p-2 text-xs">
                <code>{finding.evidence}</code>
              </pre>
            )}
          </article>
        ))}
        {warnings.length > 0 && (
          <p className="text-muted-foreground text-xs">Not fully scanned: {warnings.join(', ')}</p>
        )}
      </CardContent>
    </Card>
  )
}
