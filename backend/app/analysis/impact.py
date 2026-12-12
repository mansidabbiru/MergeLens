"""Build and print a static impact report for changed repository files."""

import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from app.analysis.dependency_graph import (
    AffectedFile,
    build_import_graph,
    find_affected_files,
)
from app.analysis.imports_resolver import resolve_imports
from app.analysis.parsing.files import parse_repo_file, python_files
from app.analysis.test_detector import TestMatchResult, is_test_file, match_tests
from app.analysis.types import ParsedFile


@dataclass(frozen=True)
class ChangedFileImpact:
    parsed: ParsedFile
    complexity: int | None
    tests: TestMatchResult


@dataclass(frozen=True)
class ImpactReport:
    files_in_graph: int
    imports_in_graph: int
    changed: list[ChangedFileImpact]
    impacts: list[AffectedFile]


def analyze_impact(root: Path, changed_paths: Iterable[str]) -> ImpactReport:
    """Parse a repository and report parse status, tests and dependents for changed paths."""
    normalized_changes = sorted({path.replace("\\", "/") for path in changed_paths})
    parsed = [parse_repo_file(root, path) for path in python_files(root)]
    parsed_by_path = {item.path: item for item in parsed}
    graph = build_import_graph(parsed)
    import_edges = resolve_imports(parsed)
    paths = {item.path for item in parsed}
    changed_test_paths = set(normalized_changes) & paths

    changed: list[ChangedFileImpact] = []
    for changed_path in normalized_changes:
        parsed_file = parsed_by_path.get(changed_path)
        if parsed_file is None:
            parsed_file = parse_repo_file(root, changed_path)
        tests_that_import = {
            importer
            for importer, imported, _line in import_edges
            if imported == changed_path and is_test_file(importer)
        }
        changed.append(
            ChangedFileImpact(
                parsed=parsed_file,
                complexity=parsed_file.max_complexity,
                tests=match_tests(
                    changed_path,
                    paths,
                    changed_test_paths,
                    tests_that_import,
                ),
            )
        )

    impacts = find_affected_files(graph, normalized_changes)
    return ImpactReport(
        files_in_graph=len(parsed),
        imports_in_graph=len({(importer, imported) for importer, imported, _ in import_edges}),
        changed=changed,
        impacts=impacts,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("changed_files", nargs="+")
    args = parser.parse_args()

    root = args.folder.resolve()
    report = analyze_impact(root, args.changed_files)
    print(f"Files: {report.files_in_graph}")
    print(f"Imports: {report.imports_in_graph}")
    for changed in report.changed:
        complexity = changed.complexity if changed.complexity is not None else "n/a"
        test_path = f" ({changed.tests.test_path})" if changed.tests.test_path else ""
        print(
            f"Changed: {changed.parsed.path} | status={changed.parsed.status.value} | "
            f"complexity={complexity} | test={changed.tests.match.value}{test_path}"
        )
    print(f"Affected files: {len(report.impacts)}")
    for impact in report.impacts:
        print(
            f"{impact.relation.value}: {impact.dependent_path} depends on "
            f"{impact.changed_path} (depth {impact.depth})"
        )
        for path, line in impact.evidence:
            print(f"  {path}:{line}")


if __name__ == "__main__":
    main()
