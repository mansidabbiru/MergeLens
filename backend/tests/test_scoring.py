"""Day 8: the risk score. Every factor's formula, missing data, and the categories."""

import pytest

from app.models.enums import RiskCategory, Severity, TestMatch
from app.scoring import config
from app.scoring.risk_score import FindingInput, ScoreInputs, category_for, compute_risk


def inputs(**changes: object) -> ScoreInputs:
    """A small, safe PR; each test changes only what it is about."""
    base: dict[str, object] = {
        "files_changed": 1,
        "lines_changed": 10,
        "python_files_changed": 1,
        "dependents": {},
        "max_changed_complexity": 3,
        "functions_changed": 1,
        "findings": [],
        "test_matches": [TestMatch.TEST_CHANGED],
        "repo_has_tests": True,
    }
    return ScoreInputs(**{**base, **changes})  # type: ignore[arg-type]


def factor(score_inputs: ScoreInputs, key: str) -> tuple[int, bool]:
    found = next(f for f in compute_risk(score_inputs).factors if f.key == key)
    return found.score, found.available


def test_weights_add_up_to_one() -> None:
    assert sum(config.WEIGHTS.values()) == pytest.approx(1.0)


def test_a_small_tested_change_is_low_risk() -> None:
    result = compute_risk(inputs())
    assert result.category == RiskCategory.LOW
    assert not result.partial
    assert [f.key for f in result.factors] == list(config.WEIGHTS)
    assert result.score == int(sum(f.points for f in result.factors) + 0.5)


@pytest.mark.parametrize(
    ("files", "lines", "expected"),
    [(1, 10, 5), (5, 200, 30), (20, 5000, 100)],  # avg(min(100, files*8), min(100, lines/10))
)
def test_changed_files_factor(files: int, lines: int, expected: int) -> None:
    assert factor(inputs(files_changed=files, lines_changed=lines), "changed_files") == (
        expected,
        True,
    )


def test_dependents_count_direct_as_one_and_indirect_as_half() -> None:
    deps = {"a.py": 1, "b.py": 1, "c.py": 2}  # 2.5 x 12 = 30
    assert factor(inputs(dependents=deps), "dependencies") == (30, True)
    many = {f"f{i}.py": 1 for i in range(20)}
    assert factor(inputs(dependents=many), "dependencies") == (100, True)


@pytest.mark.parametrize(
    ("complexity", "expected"), [(1, 0), (5, 0), (12, 47), (20, 100), (40, 100)]
)
def test_complexity_is_a_line_from_5_to_20(complexity: int, expected: int) -> None:
    assert factor(inputs(max_changed_complexity=complexity), "complexity") == (expected, True)


def test_no_changed_function_bodies_means_no_complexity_risk() -> None:
    assert factor(inputs(max_changed_complexity=None, functions_changed=0), "complexity") == (
        0,
        True,
    )


def test_findings_score_by_severity_and_cap_repeats_per_rule() -> None:
    def f(rule: str, severity: Severity, n: int) -> FindingInput:
        return FindingInput(rule, severity, f"{rule}-{n}")

    one_warning = [f("weak-hash", Severity.WARNING, 1)]
    assert factor(inputs(findings=one_warning), "static_analysis") == (15, True)
    # 5 copies of one info rule count as 2: 10 points, not 25.
    repeats = [f("swallowed", Severity.INFO, n) for n in range(5)]
    assert factor(inputs(findings=repeats), "static_analysis") == (10, True)
    # The same fingerprint twice is one finding.
    assert factor(inputs(findings=one_warning * 2), "static_analysis") == (15, True)
    # Three errors: 120, capped at 100.
    errors = [f(f"rule-{n}", Severity.ERROR, n) for n in range(3)]
    assert factor(inputs(findings=errors), "static_analysis") == (100, True)


@pytest.mark.parametrize(
    ("matches", "expected"),
    [
        ([TestMatch.TEST_CHANGED], 0),
        ([TestMatch.TEST_EXISTS], 50),
        ([TestMatch.NO_TEST_FOUND], 100),
        ([TestMatch.TEST_CHANGED, TestMatch.NO_TEST_FOUND, TestMatch.NOT_APPLICABLE], 50),
        ([TestMatch.NOT_APPLICABLE], 0),  # only tests or __init__ files changed
    ],
)
def test_tests_factor(matches: list[TestMatch], expected: int) -> None:
    assert factor(inputs(test_matches=matches), "tests") == (expected, True)


def test_missing_data_scores_50_and_marks_the_result_partial() -> None:
    no_scan = compute_risk(inputs(findings=None))
    assert factor(inputs(findings=None), "static_analysis") == (50, False)
    assert no_scan.partial
    assert factor(inputs(repo_has_tests=False), "tests") == (50, False)

    docs_only = inputs(
        python_files_changed=0,
        max_changed_complexity=None,
        test_matches=[TestMatch.NOT_APPLICABLE],
    )
    assert factor(docs_only, "dependencies") == (50, False)
    assert factor(docs_only, "complexity") == (50, False)
    assert factor(docs_only, "tests") == (50, False)


@pytest.mark.parametrize(
    ("score", "category"),
    [
        (0, RiskCategory.LOW),
        (30, RiskCategory.LOW),
        (31, RiskCategory.MEDIUM),
        (60, RiskCategory.MEDIUM),
        (61, RiskCategory.HIGH),
        (80, RiskCategory.HIGH),
        (81, RiskCategory.CRITICAL),
        (100, RiskCategory.CRITICAL),
    ],
)
def test_categories(score: int, category: RiskCategory) -> None:
    assert category_for(score) == category


def test_breakdown_is_json_ready() -> None:
    breakdown = compute_risk(inputs(findings=None)).breakdown()
    assert breakdown["partial"] is True
    first = breakdown["factors"][0]
    assert set(first) == {"key", "weight", "score", "available", "detail", "raw", "points"}
