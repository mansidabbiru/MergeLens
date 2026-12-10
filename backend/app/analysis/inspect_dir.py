"""Try the parser on any folder of Python code:

    python -m app.analysis.inspect_dir path/to/folder

Prints each file's status and its most complex functions. Nothing is run or imported.
"""

import argparse
from pathlib import Path

from app.analysis.parsing.files import parse_repo_file, python_files


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("folder", type=Path)
    cli.add_argument("--top", type=int, default=3, help="functions to show per file")
    args = cli.parse_args()

    root: Path = args.folder.resolve()
    totals: dict[str, int] = {}
    for rel_path in python_files(root):
        parsed = parse_repo_file(root, rel_path)
        totals[parsed.status.value] = totals.get(parsed.status.value, 0) + 1
        note = f"  ({parsed.error})" if parsed.error else ""
        print(
            f"{rel_path}: {parsed.status.value}, {len(parsed.functions)} functions, "
            f"{len(parsed.classes)} classes, {len(parsed.imports)} imports{note}"
        )
        worst = sorted(parsed.functions, key=lambda f: f.complexity, reverse=True)[: args.top]
        for func in worst:
            print(
                f"    {func.qualified_name} (line {func.start_line}): complexity {func.complexity}"
            )
    print(
        "Total:", ", ".join(f"{n} {status}" for status, n in sorted(totals.items())) or "no files"
    )


if __name__ == "__main__":
    main()
