"""Runs our Semgrep rules on a repo snapshot and turns the output into SecurityFinding objects.

Semgrep runs as a separate process with a hard time limit, so a slow or stuck scan can never
hang the analysis job. We only ever pass our own rules file and never log in or send
metrics, so no code or usage data leaves the server.

Try it on any folder:

    python -m app.analysis.security.semgrep_runner ../../mergelens-demo
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from app.models.enums import Severity

RULES_FILE = Path(__file__).parent / "rules" / "python.yaml"
RULE_PREFIX = "mergelens."

SCAN_TIMEOUT_SECONDS = 120  # the whole scan; past this we give up and say so
RULE_TIMEOUT_SECONDS = 10  # one rule on one file
MAX_FILE_BYTES = 1_000_000  # same cap as the parser: bigger files are skipped
MAX_EVIDENCE_LINES = 5
MAX_EVIDENCE_CHARS = 500

SEVERITIES = {"ERROR": Severity.ERROR, "WARNING": Severity.WARNING, "INFO": Severity.INFO}
SEVERITY_ORDER = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}


class SecurityScanError(Exception):
    """The scan could not finish. The message is safe to show to the user."""


@dataclass(frozen=True)
class SecurityFinding:
    rule_id: str  # e.g. "mergelens.eval-exec"
    severity: Severity
    message: str
    path: str  # relative to the repo root, with "/"
    start_line: int
    end_line: int
    evidence: str  # the matching lines, trimmed
    fingerprint: str  # stays the same when unrelated lines move; see make_fingerprint
    category: str | None = None
    cwe: str | None = None


@dataclass(frozen=True)
class ScanResult:
    findings: list[SecurityFinding]
    # Files Semgrep could not fully scan (syntax errors, timeouts). Shown in the report so a
    # file is never silently treated as clean.
    errors: list[str] = field(default_factory=list)


def semgrep_command() -> str:
    """The semgrep executable: next to this Python first (our venv), then on PATH."""
    folder = Path(sys.executable).parent
    for name in ("semgrep", "semgrep.exe"):
        if (folder / name).is_file():
            return str(folder / name)
    found = shutil.which("semgrep")
    if found is None:
        raise SecurityScanError("Semgrep is not installed")
    return found


def run_semgrep(
    repo_root: Path,
    paths: Iterable[str] | None = None,
    timeout: float = SCAN_TIMEOUT_SECONDS,
) -> ScanResult:
    """Scan `paths` (relative, with "/") inside repo_root, or the whole folder if None."""
    root = repo_root.resolve()
    if paths is None:
        targets = ["."]
    else:
        # Only real files inside the snapshot: a removed file has nothing left to scan.
        targets = sorted({p for p in paths if p.endswith(".py") and (root / p).is_file()})
        if not targets:
            return ScanResult(findings=[])

    command = [
        semgrep_command(),
        "scan",
        "--config",
        str(RULES_FILE),
        "--json",
        "--quiet",
        "--metrics=off",
        "--disable-version-check",
        "--no-git-ignore",  # snapshots have no .git; scan exactly what we pass
        "--jobs=1",  # one worker: the free Render instance has 0.1 CPU and 512 MB RAM
        f"--timeout={RULE_TIMEOUT_SECONDS}",
        f"--max-target-bytes={MAX_FILE_BYTES}",
        "--",
        *targets,
    ]
    env = {**os.environ, "SEMGREP_SEND_METRICS": "off", "SEMGREP_ENABLE_VERSION_CHECK": "0"}
    try:
        completed = subprocess.run(
            command, cwd=root, env=env, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise SecurityScanError(f"Security scan took longer than {timeout:g} seconds") from exc
    except OSError as exc:
        raise SecurityScanError("Semgrep could not be started") from exc

    # Exit code 0 = no findings, 1 = findings; anything else means Semgrep itself failed.
    try:
        output = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise SecurityScanError(f"Semgrep failed (exit code {completed.returncode})") from exc
    if completed.returncode not in (0, 1) and not output.get("results"):
        raise SecurityScanError(f"Semgrep failed (exit code {completed.returncode})")
    return parse_semgrep_output(output, root)


def parse_semgrep_output(output: dict[str, Any], repo_root: Path) -> ScanResult:
    """Normalize Semgrep's JSON: short rule ids, relative paths, our severities, evidence
    read from the file, and fingerprints. Duplicate matches are dropped."""
    findings: list[SecurityFinding] = []
    seen: set[tuple[str, str, int]] = set()
    occurrences: dict[str, int] = {}
    raw_results = sorted(
        output.get("results", []),
        key=lambda r: (r.get("path", ""), r["start"]["line"], r.get("check_id", "")),
    )
    for raw in raw_results:
        rule_id = short_rule_id(raw["check_id"])
        path = relative_path(raw["path"], repo_root)
        start, end = int(raw["start"]["line"]), int(raw["end"]["line"])
        if (rule_id, path, start) in seen:
            continue  # two patterns of one rule matched the same line
        seen.add((rule_id, path, start))
        extra = raw.get("extra", {})
        metadata = extra.get("metadata", {})
        evidence = read_evidence(repo_root / path, start, end)
        # Count identical snippets so two copies of the same bad line get different prints.
        base = f"{rule_id}|{path}|{normalize_code(evidence)}"
        occurrence = occurrences.get(base, 0)
        occurrences[base] = occurrence + 1
        findings.append(
            SecurityFinding(
                rule_id=rule_id,
                severity=SEVERITIES.get(str(extra.get("severity", "")).upper(), Severity.INFO),
                message=" ".join(str(extra.get("message", "")).split()),
                path=path,
                start_line=start,
                end_line=end,
                evidence=evidence,
                fingerprint=make_fingerprint(rule_id, path, evidence, occurrence),
                category=metadata.get("category"),
                cwe=metadata.get("cwe"),
            )
        )
    errors = sorted({describe_error(e, repo_root) for e in output.get("errors", [])})
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.path, f.start_line, f.rule_id))
    return ScanResult(findings=findings, errors=errors)


def short_rule_id(check_id: str) -> str:
    """Semgrep prefixes the rule id with the rules file's folder:
    "app.analysis.security.rules.mergelens.eval-exec" -> "mergelens.eval-exec"."""
    index = check_id.find(RULE_PREFIX)
    return check_id[index:] if index >= 0 else check_id


def relative_path(path: str, repo_root: Path) -> str:
    candidate = Path(path)
    if candidate.is_absolute():
        try:
            candidate = candidate.resolve().relative_to(repo_root)
        except ValueError:
            pass
    return PurePosixPath(candidate.as_posix()).as_posix().removeprefix("./")


def read_evidence(file: Path, start: int, end: int) -> str:
    """The matched lines, at most MAX_EVIDENCE_LINES and MAX_EVIDENCE_CHARS. We read them
    ourselves because Semgrep only includes them for logged-in users."""
    try:
        lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    last = min(end, start + MAX_EVIDENCE_LINES - 1)
    snippet = "\n".join(line.rstrip() for line in lines[start - 1 : last])
    if len(snippet) > MAX_EVIDENCE_CHARS:
        snippet = snippet[: MAX_EVIDENCE_CHARS - 3] + "..."
    return snippet


def normalize_code(code: str) -> str:
    """Whitespace-insensitive form of a snippet, so re-indenting does not change a print."""
    return re.sub(r"\s+", " ", code).strip()


def make_fingerprint(rule_id: str, path: str, evidence: str, occurrence: int = 0) -> str:
    """A stable id for one finding. It leaves out the line number on purpose: adding a line
    above the problem moves it, but it is still the same problem. Moving it to another file
    or changing the matched code gives a new fingerprint."""
    key = f"{rule_id}|{path}|{normalize_code(evidence)}|{occurrence}"
    return hashlib.sha256(key.encode()).hexdigest()


def describe_error(error: dict[str, Any], repo_root: Path) -> str:
    path = error.get("path")
    where = relative_path(path, repo_root) if path else "scan"
    kind = str(error.get("type", "error"))
    if isinstance(error.get("type"), list):  # e.g. ["PartialParsing", [...]]
        kind = str(error["type"][0])
    return f"{where}: {kind}"


def main() -> None:
    cli = argparse.ArgumentParser(description="Run the MergeLens security rules on a folder.")
    cli.add_argument("folder", type=Path)
    cli.add_argument("paths", nargs="*", help='only these files (relative, with "/")')
    args = cli.parse_args()

    result = run_semgrep(args.folder, args.paths or None)
    print(f"{len(result.findings)} finding(s)\n")
    for f in result.findings:
        print(f"{f.severity.value.upper():7}  {f.rule_id}  {f.path}:{f.start_line}")
        print(f"         {f.evidence.splitlines()[0].strip() if f.evidence else ''}")
        print(f"         fingerprint {f.fingerprint[:12]}\n")
    for error in result.errors:
        print(f"not fully scanned: {error}")


if __name__ == "__main__":
    main()
