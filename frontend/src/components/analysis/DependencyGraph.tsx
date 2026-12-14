import '@xyflow/react/dist/style.css'

import {
  Background,
  Controls,
  type Edge,
  MarkerType,
  type Node,
  Position,
  ReactFlow,
} from '@xyflow/react'
import { useMemo, useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { AnalysisDetail, TestMatch } from '@/lib/api'
import { buildGraph, explainNode, type GraphNode, type NodeKind } from '@/lib/graph'
import { cn } from '@/lib/utils'

const COLUMN_WIDTH = 280
const ROW_HEIGHT = 70

const NODE_STYLE: Record<NodeKind, React.CSSProperties> = {
  changed: { background: '#fee2e2', borderColor: '#dc2626' },
  direct: { background: '#ffedd5', borderColor: '#ea580c' },
  indirect: { background: '#fef9c3', borderColor: '#ca8a04', borderStyle: 'dashed' },
}

const KIND_LABEL: Record<NodeKind, string> = {
  changed: 'Changed',
  direct: 'Imports a changed file',
  indirect: 'Two hops away',
}

const TEST_LABEL: Record<TestMatch, string> = {
  test_changed: 'its test was updated',
  test_exists: 'a test exists but was not updated',
  no_test_found: 'no test found',
  not_applicable: 'a test or package file',
}

function fileName(path: string) {
  return path.split('/').pop() ?? path
}

// The changed files and everything that imports them, drawn as a graph. Click a file (in the
// graph or the list) to see why it is there. Arrows point from the importing file to the file
// it imports.
export function DependencyGraph({ analysis }: { analysis: AnalysisDetail }) {
  const graph = useMemo(() => buildGraph(analysis), [analysis])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const selected = graph.nodes.find((n) => n.id === selectedId) ?? null

  const nodes: Node[] = useMemo(() => {
    // Centre each column vertically, so a changed file sits level with its importers.
    const perColumn = new Map<number, number>()
    for (const n of graph.nodes) perColumn.set(n.column, (perColumn.get(n.column) ?? 0) + 1)
    return graph.nodes.map((n) => ({
      id: n.id,
      position: {
        x: n.column * COLUMN_WIDTH,
        y: (n.row - ((perColumn.get(n.column) ?? 1) - 1) / 2) * ROW_HEIGHT,
      },
      data: { label: fileName(n.id) + (n.findings.length ? ` ⚠ ${n.findings.length}` : '') },
      sourcePosition: Position.Left,
      targetPosition: Position.Right,
      style: {
        ...NODE_STYLE[n.kind],
        borderWidth: n.id === selectedId ? 3 : 1,
        fontSize: 12,
        width: 200,
      },
      ariaLabel: `${n.id}: ${KIND_LABEL[n.kind]}`,
    }))
  }, [graph, selectedId])
  const edges: Edge[] = useMemo(
    () =>
      graph.links.map((l) => ({
        id: l.id,
        source: l.source,
        target: l.target,
        markerEnd: { type: MarkerType.ArrowClosed },
        animated: l.source === selectedId || l.target === selectedId,
      })),
    [graph, selectedId],
  )

  if (graph.nodes.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Dependency graph</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground text-sm">
            No Python files changed, so there is nothing to draw.
          </p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Dependency graph</CardTitle>
        <p className="text-muted-foreground text-sm">
          Found by reading imports, so it shows files that may be affected, not proof that they are.
          Click a file to see why it is here.
        </p>
      </CardHeader>
      <CardContent className="grid gap-4 lg:grid-cols-[1fr_280px]">
        <div className="h-[420px] rounded-md border" data-testid="graph-canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodeClick={(_, node) => setSelectedId(node.id)}
            onPaneClick={() => setSelectedId(null)}
            nodesDraggable={false}
            nodesConnectable={false}
            fitView
            proOptions={{ hideAttribution: true }}
          >
            <Background />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
        <div className="space-y-4 text-sm">
          <ul aria-label="Files in the graph" className="space-y-1">
            {graph.nodes.map((n) => (
              <li key={n.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(n.id)}
                  aria-pressed={n.id === selectedId}
                  className={cn(
                    'hover:bg-muted w-full rounded px-2 py-1 text-left font-mono text-xs',
                    n.id === selectedId && 'bg-muted',
                  )}
                >
                  <span
                    className="mr-2 inline-block size-2 rounded-full"
                    style={{ background: NODE_STYLE[n.kind].borderColor as string }}
                    aria-hidden
                  />
                  {n.id}
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <NodeDetails node={selected} analysis={analysis} />
          ) : (
            <p className="text-muted-foreground text-xs">
              Red: changed. Orange: imports a changed file. Yellow, dashed: two hops away.
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function NodeDetails({ node, analysis }: { node: GraphNode; analysis: AnalysisDetail }) {
  const { links } = useMemo(() => buildGraph(analysis), [analysis])
  return (
    <section aria-label="Why this file" className="rounded-md border p-3">
      <p className="font-mono text-xs break-all">{node.id}</p>
      <Badge variant="outline" className="mt-1">
        {KIND_LABEL[node.kind]}
      </Badge>
      <ul className="mt-2 space-y-1">
        {explainNode(node, links).map((line) => (
          <li key={line}>{line}</li>
        ))}
        {node.testMatch && <li>Tests: {TEST_LABEL[node.testMatch]}.</li>}
        {node.functionsChanged !== null && <li>Functions changed: {node.functionsChanged}.</li>}
        {node.findings.map((f) => (
          <li key={f.fingerprint} className="text-red-700">
            {f.severity}: {f.rule_id.replace('mergelens.', '')} on line {f.start_line}
          </li>
        ))}
      </ul>
    </section>
  )
}
