"""Build an import graph and find files affected by changed modules."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass

import networkx as nx

from app.analysis.imports_resolver import resolve_imports
from app.analysis.test_detector import is_test_file
from app.analysis.types import ParsedFile
from app.models.enums import EdgeRelation


@dataclass(frozen=True)
class AffectedFile:
    """A file that imports a changed file, directly or through other modules."""

    changed_path: str
    dependent_path: str
    relation: EdgeRelation
    depth: int
    # Importing file and its source line for each hop, ordered toward changed_path.
    evidence: tuple[tuple[str, int], ...]


def build_import_graph(
    files: Iterable[ParsedFile],
) -> nx.MultiDiGraph[str, dict[str, object], dict[str, int]]:
    """Create a directed graph with edges from each importer to its local dependency.

    A multigraph preserves distinct import statements between the same pair of files.
    Each edge is keyed by and stores the line number from the importing file.
    """
    parsed = list(files)
    graph: nx.MultiDiGraph[str, dict[str, object], dict[str, int]] = nx.MultiDiGraph()
    graph.add_nodes_from(item.path for item in parsed)
    for importer, imported, line in resolve_imports(parsed):
        graph.add_edge(importer, imported, key=line, line=line)
    return graph


def find_affected_files(
    graph: nx.MultiDiGraph[str, dict[str, object], dict[str, int]],
    changed_paths: Iterable[str],
) -> list[AffectedFile]:
    """Find transitive non-test importers, keeping shortest path evidence."""
    changed_set = set(changed_paths)
    results: dict[tuple[str, str], AffectedFile] = {}

    for changed_path in sorted(changed_set):
        if changed_path not in graph:
            continue

        queue: deque[tuple[str, int]] = deque([(changed_path, 0)])
        evidence_by_path: dict[str, tuple[tuple[str, int], ...]] = {changed_path: ()}
        best_depth: dict[str, int] = {changed_path: 0}
        while queue:
            dependency, depth = queue.popleft()
            for importer in sorted(graph.predecessors(dependency)):
                if importer in changed_set or is_test_file(importer):
                    continue
                next_depth = depth + 1
                if next_depth > 2:
                    continue
                if next_depth >= best_depth.get(importer, float("inf")):
                    continue

                edge_data = graph.get_edge_data(importer, dependency) or {}
                line_numbers = sorted(
                    data["line"] for data in edge_data.values() if "line" in data
                )
                if not line_numbers:
                    continue

                best_depth[importer] = next_depth
                path_evidence = (
                    (importer, line_numbers[0]),
                    *evidence_by_path[dependency],
                )
                evidence_by_path[importer] = path_evidence
                results[(changed_path, importer)] = AffectedFile(
                    changed_path=changed_path,
                    dependent_path=importer,
                    relation=(
                        EdgeRelation.DIRECT if next_depth == 1 else EdgeRelation.INDIRECT
                    ),
                    depth=next_depth,
                    evidence=path_evidence,
                )
                queue.append((importer, next_depth))

    return sorted(
        results.values(),
        key=lambda item: (item.changed_path, item.depth, item.dependent_path),
    )

