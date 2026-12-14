import { describe, expect, it } from 'vitest'

import type { AnalysisDetail } from '@/lib/api'
import { buildGraph, explainNode, parseChain } from '@/lib/graph'

const file = (path: string, extra: object = {}) => ({
  path,
  change_type: 'modified',
  language: 'python',
  additions: 1,
  deletions: 1,
  parse_status: 'parsed',
  max_complexity: 2,
  functions_changed: 1,
  test_match: 'test_exists',
  matched_test_path: 'tests/test_payment.py',
  ...extra,
})

// Scenario 2 in miniature: payment.py changed; orders and refunds import it; checkout imports
// orders. README.md changed too but is not Python, so it is not drawn.
const ANALYSIS = {
  changed_files: [file('shop/payment.py'), file('README.md', { language: null })],
  dependency_edges: [
    {
      changed_path: 'shop/payment.py',
      dependent_path: 'shop/orders.py',
      relation: 'direct',
      depth: 1,
      evidence: 'shop/orders.py:7',
    },
    {
      changed_path: 'shop/payment.py',
      dependent_path: 'shop/refunds.py',
      relation: 'direct',
      depth: 1,
      evidence: 'shop/refunds.py:5',
    },
    {
      changed_path: 'shop/payment.py',
      dependent_path: 'shop/checkout.py',
      relation: 'indirect',
      depth: 2,
      evidence: 'shop/checkout.py:3 -> shop/orders.py:7',
    },
  ],
  findings: [
    {
      rule_id: 'mergelens.weak-hash',
      severity: 'warning',
      message: 'm',
      path: 'shop/payment.py',
      start_line: 9,
      end_line: 9,
      evidence: null,
      fingerprint: 'a',
    },
  ],
} as unknown as AnalysisDetail

describe('dependency graph data', () => {
  it('reads an import chain', () => {
    expect(parseChain('a.py:1 -> b/c.py:12')).toEqual([
      ['a.py', 1],
      ['b/c.py', 12],
    ])
    expect(parseChain(null)).toEqual([])
  })

  it('puts changed files first and each hop in its own column', () => {
    const { nodes, links } = buildGraph(ANALYSIS)
    expect(nodes.map((n) => [n.id, n.kind, n.column, n.row])).toEqual([
      ['shop/payment.py', 'changed', 0, 0],
      ['shop/orders.py', 'direct', 1, 0],
      ['shop/refunds.py', 'direct', 1, 1],
      ['shop/checkout.py', 'indirect', 2, 0],
    ])
    // One arrow per import, following the chain: checkout -> orders -> payment.
    expect(links.map((l) => [l.source, l.target, l.line])).toEqual([
      ['shop/orders.py', 'shop/payment.py', 7],
      ['shop/refunds.py', 'shop/payment.py', 5],
      ['shop/checkout.py', 'shop/orders.py', 3],
    ])
    expect(nodes[0].findings).toHaveLength(1)
    expect(nodes[0].testMatch).toBe('test_exists')
  })

  it('explains why each file is there', () => {
    const { nodes, links } = buildGraph(ANALYSIS)
    const byId = Object.fromEntries(nodes.map((n) => [n.id, n]))
    expect(explainNode(byId['shop/checkout.py'], links)).toEqual([
      'Imports shop/orders.py (line 3).',
      'It does not import the changed file itself, but a file it imports does.',
    ])
    expect(explainNode(byId['shop/payment.py'], links)[1]).toBe(
      'Imported by shop/orders.py, shop/refunds.py.',
    )
  })
})
