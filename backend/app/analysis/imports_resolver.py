"""Resolve parsed Python imports to files in the same repository."""

from collections.abc import Iterable
from pathlib import PurePosixPath

from app.analysis.types import ParsedFile


def _module_path(path: str) -> str:
    """Return a file's dotted module name, including package initializers."""
    module = path.removesuffix(".py")
    if module.endswith("/__init__"):
        module = module.removesuffix("/__init__")
    elif module == "__init__":
        module = ""
    return module.replace("/", ".")


def _local_candidates(
    source: str, imported_module: str, names: tuple[str, ...], level: int
) -> set[str]:
    """Build module names that a Python import can refer to inside this repo."""
    if level:
        package = _module_path(str(PurePosixPath(source).parent))
        parts = package.split(".") if package else []
        # One leading dot means current package; each additional dot moves up.
        keep = max(0, len(parts) - level + 1)
        prefix = parts[:keep]
        if imported_module:
            prefix.extend(imported_module.split("."))
        bases = [".".join(prefix)]
    else:
        bases = [imported_module] if imported_module else []

    candidates: set[str] = set()
    for base in bases:
        # For "from . import module", resolve the submodule without also
        # treating the package initializer as an imported dependency.
        if base and (imported_module or not names):
            candidates.add(base)
        for name in names:
            if name != "*":
                candidates.add(f"{base}.{name}" if base else name)
    return candidates


def resolve_imports(files: Iterable[ParsedFile]) -> set[tuple[str, str, int]]:
    """Return (importing_file, imported_file, import_line) edges for this snapshot.

    External packages and unresolved imports are ignored. Both module.py and
    module/__init__.py are recognized; output paths always use forward slashes.
    """
    parsed = list(files)
    by_module: dict[str, str] = {}
    for item in parsed:
        if item.path.endswith(".py"):
            by_module[_module_path(item.path)] = item.path

    edges: set[tuple[str, str, int]] = set()
    for item in parsed:
        if not item.path.endswith(".py"):
            continue
        for imported in item.imports:
            for candidate in _local_candidates(
                item.path, imported.module, imported.names, imported.level
            ):
                target = by_module.get(candidate)
                if target is not None and target != item.path:
                    edges.add((item.path, target, imported.line))
    return edges
