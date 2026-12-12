"""Turns what the analysis measured into a 0-100 risk score with a breakdown.

Pure functions: no database, no GitHub, no AI. The same inputs always give the same score,
and every point can be traced to one factor. The AI on Day 10 explains this score; it never
changes it.
"""

from dataclasses import asdict, dataclass, field
from typing import Any

from app.models.enums import RiskCategory, Severity, TestMatch
from app.scoring import config


@dataclass(frozen=True)
class FindingInput:
    rule_id: str
    severity: Severity
    fingerprint: str


@dataclass(frozen=True)
class ScoreInputs:
    files_changed: int
    lines_changed: int  # additions + deletions
    python_files_changed: int  # changed .py files we could parse (not removed)
    dependents: dict[str, int]  # dependent file -> its smallest depth (1 or 2)
    max_changed_complexity: int | None  # highest complexity among changed functions
    functions_changed: int
    findings: list[FindingInput] | None  # None = the security scan failed or timed out
    test_matches: list[TestMatch]  # one per changed file
    repo_has_tests: bool


@dataclass(frozen=True)
class Factor:
    key: str
    weight: float
    score: int  # 0-100 before weighting
    available: bool  # False = no data, scored MISSING_DATA_SCORE
    detail: str  # one plain sentence for the report
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def points(self) -> float:
        return self.weight * self.score


@dataclass(frozen=True)
class RiskScore:
    score: int
    category: RiskCategory
    factors: list[Factor]
    version: str = config.SCORING_VERSION

    @property
    def partial(self) -> bool:
        """True when any factor had no data: the UI shows a "Partial data" badge."""
        return any(not f.available for f in self.factors)

    def breakdown(self) -> dict[str, Any]:
        """What we store in analyses.factor_scores (JSON)."""
        return {
            "partial": self.partial,
            "factors": [{**asdict(f), "points": round(f.points, 1)} for f in self.factors],
        }


def compute_risk(inputs: ScoreInputs) -> RiskScore:
    factors = [
        changed_files_factor(inputs),
        dependencies_factor(inputs),
        complexity_factor(inputs),
        static_analysis_factor(inputs),
        tests_factor(inputs),
    ]
    total = round_half_up(sum(f.points for f in factors))
    return RiskScore(score=total, category=category_for(total), factors=factors)


def round_half_up(value: float) -> int:
    """4.5 -> 5, as people expect. Python's round() gives 4 ("banker's rounding")."""
    return int(value + 0.5)


def category_for(score: int) -> RiskCategory:
    for limit, name in config.CATEGORY_LIMITS:
        if score <= limit:
            return RiskCategory(name)
    return RiskCategory.CRITICAL


def _factor(
    key: str, score: float, detail: str, raw: dict[str, Any] | None = None, available: bool = True
) -> Factor:
    bounded = max(0, min(100, round_half_up(score)))
    return Factor(key, config.WEIGHTS[key], bounded, available, detail, raw or {})


def _missing(key: str, detail: str) -> Factor:
    return _factor(key, config.MISSING_DATA_SCORE, detail, available=False)


def changed_files_factor(inputs: ScoreInputs) -> Factor:
    by_files = min(100, inputs.files_changed * config.POINTS_PER_FILE)
    by_lines = min(100, inputs.lines_changed / config.LINES_PER_POINT)
    return _factor(
        "changed_files",
        (by_files + by_lines) / 2,
        f"{inputs.files_changed} file(s) and {inputs.lines_changed} line(s) changed.",
        {"files": inputs.files_changed, "lines": inputs.lines_changed},
    )


def dependencies_factor(inputs: ScoreInputs) -> Factor:
    if inputs.python_files_changed == 0:
        return _missing("dependencies", "No Python files changed, so imports were not traced.")
    direct = sum(1 for depth in inputs.dependents.values() if depth == 1)
    indirect = sum(1 for depth in inputs.dependents.values() if depth == 2)
    weighted = sum(config.DEPENDENT_WEIGHT.get(d, 0.0) for d in inputs.dependents.values())
    return _factor(
        "dependencies",
        min(100, weighted * config.POINTS_PER_DEPENDENT),
        f"{direct} file(s) import the changed code directly, {indirect} indirectly.",
        {"direct": direct, "indirect": indirect},
    )


def complexity_factor(inputs: ScoreInputs) -> Factor:
    if inputs.python_files_changed == 0:
        return _missing("complexity", "No Python files changed, so complexity was not measured.")
    value = inputs.max_changed_complexity
    if value is None:
        return _factor(
            "complexity",
            0,
            "No function bodies changed.",
            {"max_complexity": None, "functions_changed": 0},
        )
    span = config.COMPLEXITY_HIGH - config.COMPLEXITY_LOW
    score = (value - config.COMPLEXITY_LOW) / span * 100
    return _factor(
        "complexity",
        score,
        f"The most complex changed function has cyclomatic complexity {value}.",
        {"max_complexity": value, "functions_changed": inputs.functions_changed},
    )


def static_analysis_factor(inputs: ScoreInputs) -> Factor:
    if inputs.findings is None:
        return _missing("static_analysis", "The security scan did not finish.")
    unique = {f.fingerprint: f for f in inputs.findings}.values()
    per_rule: dict[str, int] = {}
    points = 0
    counts = {s.value: 0 for s in Severity}
    for finding in sorted(unique, key=lambda f: -config.SEVERITY_POINTS[f.severity.value]):
        counts[finding.severity.value] += 1
        seen = per_rule.get(finding.rule_id, 0)
        if seen >= config.MAX_FINDINGS_PER_RULE:
            continue  # the same mistake repeated is one problem, not five
        per_rule[finding.rule_id] = seen + 1
        points += config.SEVERITY_POINTS[finding.severity.value]
    total = sum(counts.values())
    detail = (
        "No security rule matched the changed lines."
        if total == 0
        else f"{total} security finding(s) in changed lines: "
        f"{counts['error']} error, {counts['warning']} warning, {counts['info']} info."
    )
    return _factor("static_analysis", min(100, points), detail, dict(counts))


def tests_factor(inputs: ScoreInputs) -> Factor:
    if not inputs.repo_has_tests:
        return _missing("tests", "We found no test files anywhere in this repository.")
    relevant = [m for m in inputs.test_matches if m != TestMatch.NOT_APPLICABLE]
    if not relevant:
        if inputs.python_files_changed == 0:
            return _missing("tests", "No Python source files changed.")
        return _factor("tests", 0, "Only tests or package files changed.")
    per_file = [config.TEST_POINTS[m.value] for m in relevant]
    without = sum(1 for m in relevant if m == TestMatch.NO_TEST_FOUND)
    changed = sum(1 for m in relevant if m == TestMatch.TEST_CHANGED)
    return _factor(
        "tests",
        sum(per_file) / len(per_file),
        f"{changed} of {len(relevant)} changed source file(s) changed a matching test; "
        f"{without} have no test we could find.",
        {
            "test_changed": changed,
            "test_exists": len(relevant) - changed - without,
            "no_test_found": without,
        },
    )
