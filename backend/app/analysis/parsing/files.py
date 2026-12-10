"""Decides how to read each file of a snapshot: parse it, or say why not."""

from collections.abc import Iterator
from pathlib import Path

from app.analysis.parsing.python_parser import parse_python
from app.analysis.types import ParsedFile
from app.models.enums import ParseStatus

MAX_PARSE_BYTES = 1_000_000  # bigger files are usually generated code; skip, never guess
IGNORED_DIRS = frozenset(
    {".git", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist", ".tox"}
)


def parse_repo_file(repo_root: Path, rel_path: str) -> ParsedFile:
    """`rel_path` uses "/" like GitHub does, on every operating system."""
    if not rel_path.endswith(".py"):
        return ParsedFile(rel_path, ParseStatus.UNSUPPORTED, error="Only Python is analyzed")
    file = repo_root.joinpath(*rel_path.split("/"))
    if not file.is_file():
        return ParsedFile(rel_path, ParseStatus.SKIPPED, error="Not in the snapshot")
    if file.stat().st_size > MAX_PARSE_BYTES:
        return ParsedFile(rel_path, ParseStatus.SKIPPED, error="Larger than 1 MB")
    source = file.read_bytes()
    if b"\0" in source:
        return ParsedFile(rel_path, ParseStatus.SKIPPED, error="Binary file")
    return parse_python(rel_path, source)


def python_files(repo_root: Path) -> Iterator[str]:
    """Every .py file under repo_root, as sorted "/" paths, skipping virtualenvs and caches."""
    for file in sorted(repo_root.rglob("*.py")):
        rel = file.relative_to(repo_root)
        if not IGNORED_DIRS.intersection(rel.parts[:-1]):
            yield rel.as_posix()
