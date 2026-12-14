import { Link } from 'react-router'

import { AnalysisBadge } from '@/components/analysis/AnalysisBadge'
import type { HistoryItem } from '@/lib/api'
import { timeAgo } from '@/lib/utils'

// A list of analyses, each linking to its PR's report. Used by Overview and History.
export function AnalysisTable({ items }: { items: HistoryItem[] }) {
  return (
    <table className="w-full text-sm">
      <thead className="text-muted-foreground text-left text-xs">
        <tr className="border-b">
          <th className="py-2 pr-4 font-medium">Pull request</th>
          <th className="py-2 pr-4 font-medium">Result</th>
          <th className="py-2 text-right font-medium">Started</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id} className="border-b last:border-0">
            <td className="py-2 pr-4">
              <Link to={`/pull-requests/${item.pull_request_id}`} className="hover:underline">
                #{item.pr_number} {item.pr_title}
              </Link>
              <div className="text-muted-foreground text-xs">
                {item.repository_full_name} · {item.head_sha.slice(0, 7)}
              </div>
              {item.status === 'failed' && item.error_message && (
                <div className="text-destructive text-xs">{item.error_message}</div>
              )}
            </td>
            <td className="py-2 pr-4 align-top">
              <AnalysisBadge analysis={item} />
            </td>
            <td className="text-muted-foreground py-2 text-right align-top whitespace-nowrap">
              <time dateTime={item.created_at} title={new Date(item.created_at).toLocaleString()}>
                {timeAgo(item.created_at)}
              </time>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
