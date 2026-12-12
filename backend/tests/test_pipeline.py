"""Day 8: changed lines from a diff, and the pipeline on the sample repo with a fake scanner."""

from collections.abc import Iterable
from pathlib import Path

from app.analysis.diff_lines import changed_lines, touches
from app.analysis.pipeline import PrFile, run_pipeline
from app.analysis.security.semgrep_runner import ScanResult, SecurityFinding, SecurityScanError
from app.models.enums import ChangeType, EdgeRelation, ParseStatus, Severity, TestMatch

SAMPLE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"

PATCH = """\
@@ -2,4 +2,5 @@ import os
 keep = 1
-old = 2
+new = 2
+extra = 3
 keep_too = 4
@@ -20,2 +21,1 @@ def later():
 context
-gone = 5
"""


def test_changed_lines_reads_hunks() -> None:
    # line 3 replaced, line 4 added, and line 23: where "gone" was removed.
    assert changed_lines(PATCH) == {3, 4, 22}
    assert changed_lines(None) is None
    assert changed_lines("@@ -1 +1 @@\n-a\n+b\n\\ No newline at end of file\n") == {1}


def test_touches() -> None:
    assert touches({5}, 1, 10)
    assert not touches({11}, 1, 10)
    assert touches(None, 1, 10)  # unknown diff: assume the whole file changed


def no_findings(root: Path, paths: Iterable[str]) -> ScanResult:
    return ScanResult(findings=[])


def test_changing_payment_scores_its_dependents_and_tests() -> None:
    files = [PrFile("app/payment.py", ChangeType.MODIFIED, additions=3, deletions=1, patch=None)]
    result = run_pipeline(SAMPLE_REPO, files, scanner=no_findings)

    [item] = result.files
    assert item.parsed.status == ParseStatus.PARSED
    assert item.language == "python"
    assert item.functions_changed == len(item.parsed.functions)  # no patch: all of them
    assert item.tests.match == TestMatch.TEST_EXISTS
    assert [(i.dependent_path, i.relation) for i in result.impacts] == [
        ("app/orders.py", EdgeRelation.DIRECT),
        ("app/checkout.py", EdgeRelation.INDIRECT),
    ]
    factors = {f.key: f for f in result.score.factors}
    assert factors["dependencies"].raw == {"direct": 1, "indirect": 1}
    assert factors["tests"].score == 50
    assert not result.score.partial


def test_only_functions_the_diff_touches_count() -> None:
    first_line = "@@ -1,1 +1,1 @@\n-x\n+y\n"  # only line 1: an import, no function
    files = [PrFile("app/payment.py", ChangeType.MODIFIED, 1, 1, patch=first_line)]
    [item] = run_pipeline(SAMPLE_REPO, files, scanner=no_findings).files
    assert item.functions_changed == 0
    assert item.max_changed_complexity is None


def test_findings_outside_the_changed_lines_are_dropped() -> None:
    def scanner(root: Path, paths: Iterable[str]) -> ScanResult:
        assert list(paths) == ["app/payment.py"]
        return ScanResult(
            findings=[
                SecurityFinding(
                    "mergelens.eval-exec", Severity.ERROR, "m", "app/payment.py", 1, 1, "x", "a"
                ),
                SecurityFinding(
                    "mergelens.weak-hash", Severity.WARNING, "m", "app/payment.py", 30, 30, "y", "b"
                ),
            ]
        )

    patch = "@@ -1,1 +1,1 @@\n-x\n+y\n"
    files = [PrFile("app/payment.py", ChangeType.MODIFIED, 1, 1, patch=patch)]
    result = run_pipeline(SAMPLE_REPO, files, scanner=scanner)
    assert [f.rule_id for f in result.findings] == ["mergelens.eval-exec"]
    assert next(f for f in result.score.factors if f.key == "static_analysis").score == 40


def test_a_failed_scan_makes_the_score_partial_not_the_analysis_fail() -> None:
    def broken(root: Path, paths: Iterable[str]) -> ScanResult:
        raise SecurityScanError("Security scan took longer than 120 seconds")

    files = [PrFile("app/payment.py", ChangeType.MODIFIED, 1, 1)]
    result = run_pipeline(SAMPLE_REPO, files, scanner=broken)
    assert result.scan_error == "Security scan took longer than 120 seconds"
    assert result.score.partial


def test_removed_and_non_python_files_are_listed_but_not_measured() -> None:
    files = [
        PrFile("app/gone.py", ChangeType.REMOVED, 0, 10),
        PrFile("README.md", ChangeType.MODIFIED, 2, 0),
    ]
    result = run_pipeline(SAMPLE_REPO, files, scanner=no_findings)
    assert [f.pr_file.path for f in result.files] == ["app/gone.py", "README.md"]
    assert result.score.partial  # nothing Python left to measure: those factors score 50
    factors = {f.key: f for f in result.score.factors}
    assert not factors["dependencies"].available
    assert not factors["complexity"].available
