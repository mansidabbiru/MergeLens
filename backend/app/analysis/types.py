"""Plain data the analysis engine produces. No database, no HTTP: easy to test and reuse.

The pipeline (Day 8) turns these into ChangedFile, DependencyEdge and Finding rows.
"""

from dataclasses import dataclass, field

from app.models.enums import ParseStatus


@dataclass(frozen=True)
class ImportInfo:
    """One imported module. `from ..pkg import a, b` gives module="pkg", names=("a", "b"),
    level=2. `import os` gives module="os", names=(), level=0."""

    module: str
    names: tuple[str, ...]
    level: int  # number of leading dots: 0 = absolute import
    line: int


@dataclass(frozen=True)
class FunctionInfo:
    name: str
    qualified_name: str  # "OrderService.place" for a method, "charge" for a function
    start_line: int  # 1-based, like an editor
    end_line: int
    complexity: int
    calls: tuple[str, ...]  # what it calls, as written: "charge", "self.repo.save"


@dataclass(frozen=True)
class ClassInfo:
    name: str
    start_line: int
    end_line: int
    bases: tuple[str, ...]


@dataclass
class ParsedFile:
    path: str  # relative to the repo root, always with "/" (also on Windows)
    status: ParseStatus
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)
    error: str | None = None  # why it is partial, skipped or unsupported

    @property
    def max_complexity(self) -> int | None:
        return max((f.complexity for f in self.functions), default=None)
