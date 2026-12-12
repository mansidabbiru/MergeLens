import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { DependencyEdge } from '@/lib/api'

// Files that may be affected because they import a changed file. Static analysis shows a
// possible impact, not a confirmed one, and the wording says so.
export function Dependents({ edges }: { edges: DependencyEdge[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Files that may be affected ({edges.length})</CardTitle>
      </CardHeader>
      <CardContent>
        {edges.length === 0 ? (
          <p className="text-muted-foreground text-sm">No other file imports the changed code.</p>
        ) : (
          <ul className="divide-y text-sm">
            {edges.map((edge) => (
              <li key={`${edge.changed_path}:${edge.dependent_path}`} className="py-2">
                <span className="font-mono text-xs">{edge.dependent_path}</span>{' '}
                <span className="text-muted-foreground">
                  {edge.relation === 'direct' ? 'imports' : 'indirectly depends on'}{' '}
                  <span className="font-mono text-xs">{edge.changed_path}</span>
                </span>
                {edge.evidence && (
                  <span className="text-muted-foreground block font-mono text-xs">
                    via {edge.evidence}
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
