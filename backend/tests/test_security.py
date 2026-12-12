"""Day 7: our Semgrep rules, the runner, normalization and fingerprints."""

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest

from app.analysis.security.semgrep_runner import (
    RULES_FILE,
    SecurityScanError,
    make_fingerprint,
    parse_semgrep_output,
    run_semgrep,
    semgrep_command,
    short_rule_id,
)
from app.models.enums import Severity

RULE_EXAMPLES = Path(__file__).parent / "fixtures" / "semgrep" / "python.py"


def semgrep_works() -> bool:
    env = {**os.environ, "SEMGREP_ENABLE_VERSION_CHECK": "0", "SEMGREP_SEND_METRICS": "off"}
    try:
        result = subprocess.run(
            [semgrep_command(), "--version", "--disable-version-check"],
            capture_output=True,
            timeout=60,
            env=env,
        )
    except (SecurityScanError, OSError, subprocess.TimeoutExpired):
        return False
    if result.returncode != 0:
        return False
    # `--version` can succeed while the scan engine itself crashes (seen on Windows),
    # so also run one tiny real scan.
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "probe.py").write_text("x = 1\n", encoding="utf-8")
        try:
            run_semgrep(Path(tmp), ["probe.py"])
        except SecurityScanError:
            return False
    return True


# Tests that run the real Semgrep. CI always has it; on a machine where it cannot start
# (e.g. some Windows setups) they are skipped with this reason instead of failing.
needs_semgrep = pytest.mark.skipif(
    not semgrep_works(), reason="Semgrep cannot run here; use Docker"
)

# The file demo scenario 3 adds: four planted problems.
REPORTS = '''\
"""Admin reports: export orders for the finance team."""

import sqlite3
import subprocess

ADMIN_API_TOKEN = "demo-admin-token-4f9c2b7e1a"


def orders_for_customer(db_path: str, customer: str) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    query = f"SELECT id, total FROM orders WHERE customer = '{customer}'"
    return conn.execute(query).fetchall()


def filter_orders(rows: list[tuple], expression: str) -> list[tuple]:
    return [row for row in rows if eval(expression, {"id": row[0], "total": row[1]})]


def export_to_file(rows: list[tuple], filename: str) -> None:
    subprocess.run(f"echo done > exports/{filename}", shell=True, check=True)
'''

SAFE = """\
import os
import subprocess


def export(filename: str) -> None:
    token = os.environ["ADMIN_API_TOKEN"]
    subprocess.run(["cp", "orders.csv", filename], check=True)
"""


def write(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@needs_semgrep
def test_every_rule_passes_its_examples() -> None:
    """The ruleid/ok annotations in tests/fixtures/semgrep/python.py all hold."""
    result = subprocess.run(
        [
            semgrep_command(),
            "--test",
            "--metrics=off",
            "--config",
            str(RULES_FILE),
            str(RULE_EXAMPLES),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        env={**os.environ, "SEMGREP_ENABLE_VERSION_CHECK": "0", "SEMGREP_SEND_METRICS": "off"},
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_rules_file_has_between_10_and_15_rules_with_messages() -> None:
    text = RULES_FILE.read_text(encoding="utf-8")
    ids = re.findall(r"^  - id: (\S+)$", text, flags=re.MULTILINE)
    assert 10 <= len(ids) <= 15
    assert all(rule_id.startswith("mergelens.") for rule_id in ids)
    assert len(set(ids)) == len(ids)
    # Each rule has a severity, a message and a CWE number.
    for key in (
        r"^    severity: (ERROR|WARNING|INFO)$",
        r"^    message: ",
        r'^      cwe: "CWE-\d+"$',
    ):
        assert len(re.findall(key, text, flags=re.MULTILINE)) == len(ids), key


@needs_semgrep
def test_scenario_3_finds_all_four_problems(tmp_path: Path) -> None:
    root = write(tmp_path, {"shop/reports.py": REPORTS, "shop/safe.py": SAFE})
    result = run_semgrep(root)
    found = [(f.rule_id, f.severity, f.path, f.start_line) for f in result.findings]
    # Errors first, then by file and line.
    assert found == [
        ("mergelens.sql-built-from-string", Severity.ERROR, "shop/reports.py", 12),
        ("mergelens.eval-exec", Severity.ERROR, "shop/reports.py", 16),
        ("mergelens.subprocess-shell-true", Severity.ERROR, "shop/reports.py", 20),
        ("mergelens.hardcoded-secret", Severity.WARNING, "shop/reports.py", 6),
    ]
    sql = result.findings[0]
    assert sql.evidence == "    return conn.execute(query).fetchall()"
    assert sql.cwe == "CWE-89"
    assert "parameters" in sql.message
    assert result.errors == []


@needs_semgrep
def test_only_the_listed_python_files_are_scanned(tmp_path: Path) -> None:
    root = write(tmp_path, {"shop/reports.py": REPORTS, "shop/safe.py": SAFE})
    assert run_semgrep(root, ["shop/safe.py"]).findings == []
    # Removed and non-Python files are skipped; with nothing left Semgrep is not even run.
    assert run_semgrep(root, ["shop/gone.py", "README.md"]).findings == []
    assert len(run_semgrep(root, ["shop/reports.py", "shop/gone.py"]).findings) == 4


@needs_semgrep
def test_fingerprints_survive_moved_lines_but_not_changed_code(tmp_path: Path) -> None:
    root = write(tmp_path, {"a.py": "import os\nos.system(cmd)\n"})
    before = run_semgrep(root).findings[0]

    write(root, {"a.py": "import os\n\n# a new comment\nos.system(cmd)\n"})
    moved = run_semgrep(root).findings[0]
    assert moved.start_line != before.start_line
    assert moved.fingerprint == before.fingerprint

    write(root, {"a.py": "import os\nos.system(other_cmd)\n"})
    assert run_semgrep(root).findings[0].fingerprint != before.fingerprint


@needs_semgrep
def test_identical_lines_get_different_fingerprints(tmp_path: Path) -> None:
    root = write(tmp_path, {"a.py": "import os\nos.system(cmd)\nos.system(cmd)\n"})
    first, second = run_semgrep(root).findings
    assert first.fingerprint != second.fingerprint


def test_fingerprint_ignores_whitespace() -> None:
    assert make_fingerprint("r", "a.py", "os.system( cmd )") == make_fingerprint(
        "r", "a.py", "  os.system(  cmd )"
    )
    assert make_fingerprint("r", "a.py", "x") != make_fingerprint("r", "b.py", "x")


@needs_semgrep
def test_a_file_with_syntax_errors_is_still_scanned(tmp_path: Path) -> None:
    # Semgrep recovers from the broken line and still finds the eval below it.
    root = write(tmp_path, {"broken.py": "def oops(:\n    pass\n\neval(x)\n"})
    assert [f.rule_id for f in run_semgrep(root).findings] == ["mergelens.eval-exec"]


def test_short_rule_id() -> None:
    assert short_rule_id("app.analysis.security.rules.mergelens.eval-exec") == "mergelens.eval-exec"
    assert short_rule_id("mergelens.eval-exec") == "mergelens.eval-exec"


def test_output_is_normalized_and_deduplicated(tmp_path: Path) -> None:
    write(tmp_path, {"a.py": "x = 1\neval(code)\n"})
    match: dict[str, Any] = {
        "check_id": "rules.mergelens.eval-exec",
        "path": str(tmp_path / "a.py"),
        "start": {"line": 2},
        "end": {"line": 2},
        "extra": {
            "message": "Runs\n  code.",
            "severity": "ERROR",
            "metadata": {"cwe": "CWE-95"},
            "lines": "requires login",
        },
    }
    other = {
        **match,
        "extra": {**match["extra"], "severity": "SOMETHING_NEW"},
        "start": {"line": 1},
    }
    result = parse_semgrep_output({"results": [match, match, other], "errors": []}, tmp_path)
    assert [(f.path, f.start_line, f.severity) for f in result.findings] == [
        ("a.py", 2, Severity.ERROR),
        ("a.py", 1, Severity.INFO),  # unknown severities become INFO, never dropped
    ]
    assert result.findings[0].message == "Runs code."
    assert result.findings[0].evidence == "eval(code)"


def test_a_slow_scan_times_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def too_slow(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="semgrep", timeout=1)

    monkeypatch.setattr(subprocess, "run", too_slow)
    with pytest.raises(SecurityScanError, match="longer than 1 seconds"):
        run_semgrep(write(tmp_path, {"a.py": "x = 1\n"}), timeout=1)


def test_a_crashed_scan_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def crashed(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args="semgrep", returncode=2, stdout="", stderr="boom")

    monkeypatch.setattr(subprocess, "run", crashed)
    with pytest.raises(SecurityScanError, match="exit code 2"):
        run_semgrep(write(tmp_path, {"a.py": "x = 1\n"}))
