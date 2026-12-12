import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { ChangedFile, TestMatch } from '@/lib/api'

const TEST_LABEL: Record<TestMatch, string> = {
  test_changed: 'Test updated',
  test_exists: 'Test not updated',
  no_test_found: 'No test found',
  not_applicable: '—',
}

const TEST_STYLE: Record<TestMatch, string> = {
  test_changed: 'text-green-700',
  test_exists: 'text-yellow-700',
  no_test_found: 'text-red-700',
  not_applicable: 'text-muted-foreground',
}

export function ChangedFiles({ files }: { files: ChangedFile[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Changed files ({files.length})</CardTitle>
      </CardHeader>
      <CardContent className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-muted-foreground text-left text-xs">
            <tr>
              <th className="py-2 pr-4 font-medium">File</th>
              <th className="py-2 pr-4 font-medium">Lines</th>
              <th className="py-2 pr-4 font-medium">Functions changed</th>
              <th className="py-2 pr-4 font-medium">Max complexity</th>
              <th className="py-2 font-medium">Tests</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {files.map((file) => (
              <tr key={file.path}>
                <td className="py-2 pr-4">
                  <span className="font-mono text-xs break-all">{file.path}</span>{' '}
                  {file.change_type !== 'modified' && (
                    <Badge variant="outline">{file.change_type}</Badge>
                  )}{' '}
                  {(file.parse_status === 'partial' || file.parse_status === 'unsupported') && (
                    <Badge variant="secondary" title="Not fully analyzed: never treated as safe">
                      {file.parse_status === 'partial' ? 'syntax errors' : 'not analyzed'}
                    </Badge>
                  )}
                </td>
                <td className="py-2 pr-4 tabular-nums">
                  <span className="text-green-700">+{file.additions}</span>{' '}
                  <span className="text-red-700">−{file.deletions}</span>
                </td>
                <td className="py-2 pr-4 tabular-nums">
                  {file.language ? file.functions_changed : '—'}
                </td>
                <td className="py-2 pr-4 tabular-nums">{file.max_complexity ?? '—'}</td>
                <td className={`py-2 ${TEST_STYLE[file.test_match]}`}>
                  {TEST_LABEL[file.test_match]}
                  {file.matched_test_path && file.test_match !== 'not_applicable' && (
                    <span className="text-muted-foreground block font-mono text-xs">
                      {file.matched_test_path}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  )
}
