"""The analysis pipeline: from a PR's changed files and a snapshot folder to a scored result.

    1. parse the repo and build the import graph  (Days 5-6, analyze_impact)
    2. find the functions each diff touches        (diff_lines)
    3. scan the changed Python files with Semgrep  (Day 7), keep findings on changed lines
    4. score it                                    (scoring.risk_score)

Plain Python: no database, no HTTP. The background job (services/analysis_jobs.py) downloads
the snapshot, calls run_pipeline, and saves what it returns.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from app.analysis.dependency_graph import AffectedFile
from app.analysis.diff_lines import changed_lines, touches
from app.analysis.impact import analyze_impact
from app.analysis.parsing.files import python_files
from app.analysis.security.semgrep_runner import (
    ScanResult,
    SecurityFinding,
    SecurityScanError,
    run_semgrep,
)
from app.analysis.test_detector import TestMatchResult, is_test_file
from app.analysis.types import ParsedFile
from app.models.enums import ChangeType, ParseStatus
from app.scoring.risk_score import FindingInput, RiskScore, ScoreInputs, compute_risk

Scanner = Callable[[Path, Iterable[str]], ScanResult]


@dataclass(frozen=True)
class PrFile:
    """One entry of GitHub's "list pull request files"."""

    path: str
    change_type: ChangeType
    additions: int = 0
    deletions: int = 0
    patch: str | None = None
    previous_path: str | None = None


@dataclass(frozen=True)
class FileResult:
    pr_file: PrFile
    parsed: ParsedFile
    language: str | None
    functions_changed: int
    max_changed_complexity: int | None
    tests: TestMatchResult


@dataclass(frozen=True)
class PipelineResult:
    files: list[FileResult]
    impacts: list[AffectedFile]
    findings: list[SecurityFinding]  # only those on changed lines
    scan_error: str | None  # why the security scan did not finish, if it did not
    scan_warnings: list[str]  # files Semgrep could not fully scan
    score: RiskScore


def run_pipeline(
    repo_root: Path, pr_files: list[PrFile], scanner: Scanner | None = None
) -> PipelineResult:
    """`scanner` defaults to the real Semgrep runner; tests can pass a fake one."""
    scan_files = scanner or run_semgrep
    # 1. Parse everything, build the graph, match tests. Removed files are not in the
    #    snapshot any more: they come back as "skipped" with nothing to measure.
    report = analyze_impact(repo_root, [f.path for f in pr_files])
    parsed_by_path = {item.parsed.path: item for item in report.changed}

    # 2. Which functions did each diff touch?
    files: list[FileResult] = []
    diff_by_path: dict[str, set[int] | None] = {}
    for pr_file in pr_files:
        item = parsed_by_path[pr_file.path]
        lines = None if pr_file.change_type == ChangeType.ADDED else changed_lines(pr_file.patch)
        diff_by_path[pr_file.path] = lines
        touched = [fn for fn in item.parsed.functions if touches(lines, fn.start_line, fn.end_line)]
        files.append(
            FileResult(
                pr_file=pr_file,
                parsed=item.parsed,
                language="python" if pr_file.path.endswith(".py") else None,
                functions_changed=len(touched),
                max_changed_complexity=max((fn.complexity for fn in touched), default=None),
                tests=item.tests,
            )
        )

    # 3. Security scan of the changed Python files that still exist.
    to_scan = [
        f.pr_file.path
        for f in files
        if f.language == "python" and f.pr_file.change_type != ChangeType.REMOVED
    ]
    findings: list[SecurityFinding] = []
    scan_error: str | None = None
    scan_warnings: list[str] = []
    try:
        scan = scan_files(repo_root, to_scan) if to_scan else ScanResult(findings=[])
        scan_warnings = scan.errors
        # Only what this PR touched: old problems elsewhere in the file are not its fault.
        findings = [
            f for f in scan.findings if touches(diff_by_path.get(f.path), f.start_line, f.end_line)
        ]
    except SecurityScanError as exc:
        scan_error = str(exc)

    # 4. Score.
    measured = [
        f
        for f in files
        if f.language == "python"
        and f.pr_file.change_type != ChangeType.REMOVED
        and f.parsed.status in (ParseStatus.PARSED, ParseStatus.PARTIAL)
    ]
    dependents: dict[str, int] = {}
    for impact in report.impacts:  # one file can depend on two changed files: keep the nearest
        dependents[impact.dependent_path] = min(
            impact.depth, dependents.get(impact.dependent_path, impact.depth)
        )
    complexities = [f.max_changed_complexity for f in measured if f.max_changed_complexity]
    score = compute_risk(
        ScoreInputs(
            files_changed=len(pr_files),
            lines_changed=sum(f.additions + f.deletions for f in pr_files),
            python_files_changed=len(measured),
            dependents=dependents,
            max_changed_complexity=max(complexities, default=None),
            functions_changed=sum(f.functions_changed for f in measured),
            findings=None
            if scan_error
            else [FindingInput(f.rule_id, f.severity, f.fingerprint) for f in findings],
            test_matches=[
                f.tests.match for f in files if f.pr_file.change_type != ChangeType.REMOVED
            ],
            repo_has_tests=any(is_test_file(p) for p in python_files(repo_root)),
        )
    )
    return PipelineResult(
        files=files,
        impacts=report.impacts,
        findings=findings,
        scan_error=scan_error,
        scan_warnings=scan_warnings,
        score=score,
    )
