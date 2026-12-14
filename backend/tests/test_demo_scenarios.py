"""End to end on the real demo repository: the three scenario pull requests must keep the
scores the README and the demo video show (7 low, 33 medium, 41 medium).

tests/fixtures/demo holds a copy of mergelens-demo's main branch (base/) and, for each
scenario, the changed files and GitHub-style patches. Nothing is faked: the parser, the
dependency graph, test matching, real Semgrep and the scoring all run. If a scoring or
analysis change moves one of these numbers, this test fails and says which factor moved.
"""

import shutil
from pathlib import Path

import pytest

from app.analysis.pipeline import PrFile, run_pipeline
from app.models.enums import ChangeType, RiskCategory
from tests.test_security import needs_semgrep

DEMO = Path(__file__).parent / "fixtures" / "demo"

# (branch, [(path, change type, additions, deletions)], score, category, findings)
SCENARIOS = [
    (
        "scenario-1-low-risk",
        [
            ("shop/utils/text.py", ChangeType.MODIFIED, 5, 2),
            ("tests/test_text.py", ChangeType.MODIFIED, 4, 0),
        ],
        7,
        RiskCategory.LOW,
        0,
    ),
    (
        "scenario-2-payment-rounding",
        [("shop/payment.py", ChangeType.MODIFIED, 9, 5)],
        33,
        RiskCategory.MEDIUM,
        0,
    ),
    (
        "scenario-3-order-export",
        [("shop/reports.py", ChangeType.ADDED, 22, 0)],
        41,
        RiskCategory.MEDIUM,
        4,
    ),
]


def checkout(branch: str, tmp_path: Path) -> Path:
    """main, with the scenario's changed files laid on top: the PR's head commit."""
    root = tmp_path / "repo"
    shutil.copytree(DEMO / "base", root)
    shutil.copytree(DEMO / branch / "files", root, dirs_exist_ok=True)
    return root


def pr_files(branch: str, changes: list[tuple[str, ChangeType, int, int]]) -> list[PrFile]:
    return [
        PrFile(
            path,
            change_type,
            additions=additions,
            deletions=deletions,
            patch=(DEMO / branch / f"{path.replace('/', '_')}.patch").read_text(),
        )
        for path, change_type, additions, deletions in changes
    ]


@needs_semgrep
@pytest.mark.parametrize(
    ("branch", "changes", "score", "category", "findings"),
    SCENARIOS,
    ids=[s[0] for s in SCENARIOS],
)
def test_demo_scenario_keeps_its_score(
    tmp_path: Path,
    branch: str,
    changes: list[tuple[str, ChangeType, int, int]],
    score: int,
    category: RiskCategory,
    findings: int,
) -> None:
    result = run_pipeline(checkout(branch, tmp_path), pr_files(branch, changes))

    factors = {f.key: (f.score, f.detail) for f in result.score.factors}
    assert (result.score.score, result.score.category) == (score, category), factors
    assert len(result.findings) == findings
    assert result.score.version == "1.0.0"


@needs_semgrep
def test_payment_change_reaches_every_module_that_imports_it(tmp_path: Path) -> None:
    branch, changes = SCENARIOS[1][0], SCENARIOS[1][1]
    result = run_pipeline(checkout(branch, tmp_path), pr_files(branch, changes))

    direct = {i.dependent_path for i in result.impacts if i.depth == 1}
    # The six modules added to the demo on Day 11 all import shop.payment.
    for module in ["invoices", "refunds", "subscriptions", "gift_cards", "shipping", "loyalty"]:
        assert f"shop/{module}.py" in direct
