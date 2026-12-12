"""Which lines of the new version of a file a PR touched, read from GitHub's unified diff.

    @@ -10,7 +10,8 @@ def charge(...):     <- the hunk starts at new line 10
     unchanged line                         <- line 10
    -removed line                           <- not in the new file
    +added line                             <- line 11: changed

A removed line has no new line number, so we mark the new line where it used to be: deleting
a guard clause inside a function still counts as changing that function.
"""

import re

HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def changed_lines(patch: str | None) -> set[int] | None:
    """New-file line numbers that were added or sit where lines were removed.

    None means "unknown": GitHub leaves the patch out for binary and very large diffs, and
    the caller then treats the whole file as changed.
    """
    if patch is None:
        return None
    lines: set[int] = set()
    new_line = 0
    for row in patch.splitlines():
        header = HUNK_HEADER.match(row)
        if header:
            new_line = int(header.group(1))
            continue
        if row.startswith("+"):
            lines.add(new_line)
            new_line += 1
        elif row.startswith("-"):
            lines.add(max(new_line, 1))
        elif row.startswith("\\"):
            continue  # "\ No newline at end of file"
        else:
            new_line += 1
    return lines


def touches(changed: set[int] | None, start: int, end: int) -> bool:
    """Does the range start..end (inclusive) contain a changed line? Unknown means yes."""
    if changed is None:
        return True
    return any(start <= line <= end for line in changed)
