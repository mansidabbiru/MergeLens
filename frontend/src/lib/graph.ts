import type { AnalysisDetail, Finding, TestMatch } from '@/lib/api'

// Turns an analysis into a small graph: changed files on the left, files that import them
// to the right (one column per hop). Pure data, so it is easy to test; DependencyGraph.tsx
// draws it with React Flow.

export type NodeKind = 'changed' | 'direct' | 'indirect'

export interface GraphNode {
  id: string // the file path
  kind: NodeKind
  column: number // 0 = changed, 1 = imports a changed file, 2 = two hops away
  row: number
  findings: Finding[]
  testMatch: TestMatch | null // changed files only
  functionsChanged: number | null
}

export interface GraphLink {
  id: string
  source: string // the importing file
  target: string // the file it imports
  line: number | null // where the import is, in `source`
}

// "app/checkout.py:1 -> app/orders.py:3" -> [["app/checkout.py", 1], ["app/orders.py", 3]]
export function parseChain(evidence: string | null): [string, number | null][] {
  if (!evidence) return []
  return evidence.split(' -> ').map((hop) => {
    const match = /^(.*):(\d+)$/.exec(hop.trim())
    return match ? [match[1], Number(match[2])] : [hop.trim(), null]
  })
}

export function buildGraph(analysis: AnalysisDetail): { nodes: GraphNode[]; links: GraphLink[] } {
  const column = new Map<string, number>()
  const links = new Map<string, GraphLink>()

  const changedPython = analysis.changed_files.filter(
    (f) => f.language === 'python' && f.change_type !== 'removed',
  )
  for (const file of changedPython) column.set(file.path, 0)

  for (const edge of analysis.dependency_edges) {
    const hops = parseChain(edge.evidence)
    // The chain runs from the dependent toward the changed file; without one, link directly.
    const path = hops.length > 0 ? hops : [[edge.dependent_path, null] as [string, number | null]]
    path.forEach(([file, line], i) => {
      const target = i + 1 < path.length ? path[i + 1][0] : edge.changed_path
      const distance = path.length - i // hops from this file to the changed file
      if (!column.has(file) || (column.get(file) as number) > distance) column.set(file, distance)
      if (!column.has(target)) column.set(target, distance - 1)
      const id = `${file}->${target}`
      if (!links.has(id)) links.set(id, { id, source: file, target, line })
    })
  }

  const findingsByFile = new Map<string, Finding[]>()
  for (const finding of analysis.findings) {
    findingsByFile.set(finding.path, [...(findingsByFile.get(finding.path) ?? []), finding])
  }
  const changedByPath = new Map(analysis.changed_files.map((f) => [f.path, f]))

  const rows = new Map<number, number>()
  const nodes = [...column.entries()]
    .sort(([a, ca], [b, cb]) => ca - cb || a.localeCompare(b))
    .map(([id, col]): GraphNode => {
      const row = rows.get(col) ?? 0
      rows.set(col, row + 1)
      const changed = changedByPath.get(id)
      return {
        id,
        kind: col === 0 ? 'changed' : col === 1 ? 'direct' : 'indirect',
        column: col,
        row,
        findings: findingsByFile.get(id) ?? [],
        testMatch: changed && col === 0 ? changed.test_match : null,
        functionsChanged: changed && col === 0 ? changed.functions_changed : null,
      }
    })
  return { nodes, links: [...links.values()] }
}

// Why is this file in the graph? Plain sentences for the details panel.
export function explainNode(node: GraphNode, links: GraphLink[]): string[] {
  const at = (line: number | null) => (line === null ? '' : ` (line ${line})`)
  const imports = links.filter((l) => l.source === node.id)
  const importedBy = links.filter((l) => l.target === node.id)
  const lines: string[] = []
  if (node.kind === 'changed') {
    lines.push('Changed in this pull request.')
    if (importedBy.length > 0) {
      lines.push(`Imported by ${importedBy.map((l) => l.source).join(', ')}.`)
    } else {
      lines.push('No other file imports it.')
    }
  } else {
    for (const link of imports) lines.push(`Imports ${link.target}${at(link.line)}.`)
    lines.push(
      node.kind === 'direct'
        ? 'A change to that file may change how this one behaves.'
        : 'It does not import the changed file itself, but a file it imports does.',
    )
  }
  return lines
}
