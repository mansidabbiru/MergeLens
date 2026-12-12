"""Day 6: import resolution, the dependency graph, test matching and the impact report."""

from pathlib import Path

import pytest

from app.analysis.dependency_graph import build_import_graph, find_affected_files
from app.analysis.impact import analyze_impact
from app.analysis.imports_resolver import resolve_imports
from app.analysis.test_detector import is_test_file, match_tests
from app.analysis.types import ImportInfo, ParsedFile
from app.models.enums import EdgeRelation, ParseStatus, TestMatch

SAMPLE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"


def imp(module: str, *names: str, level: int = 0, line: int = 1) -> ImportInfo:
    return ImportInfo(module=module, names=names, level=level, line=line)


def fake_file(path: str, *imports: ImportInfo) -> ParsedFile:
    return ParsedFile(path=path, status=ParseStatus.PARSED, imports=list(imports))


def links(*files: ParsedFile) -> set[tuple[str, str]]:
    """The (importer, imported) pairs, without line numbers."""
    return {(a, b) for a, b, _ in resolve_imports(files)}


# --- resolver ------------------------------------------------------------------------------

PACKAGE = [fake_file("app/__init__.py"), fake_file("app/payment.py")]


def test_absolute_import_keeps_its_line_number() -> None:
    orders = fake_file("app/orders.py", imp("app.payment", "charge", line=3))
    assert resolve_imports([*PACKAGE, orders]) == {("app/orders.py", "app/payment.py", 3)}


@pytest.mark.parametrize(
    "statement",
    [
        imp("app.payment", "charge"),  # from app.payment import charge
        imp("app.payment"),  # import app.payment
        imp("payment", "charge", level=1),  # from .payment import charge
        imp("", "payment", level=1),  # from . import payment
        imp("app", "payment"),  # from app import payment (a submodule)
    ],
)
def test_import_forms_that_reach_payment(statement: ImportInfo) -> None:
    assert ("app/orders.py", "app/payment.py") in links(
        *PACKAGE, fake_file("app/orders.py", statement)
    )


def test_two_dots_climb_one_package() -> None:
    money = fake_file("app/utils/money.py", imp("payment", "charge", level=2))
    files = [*PACKAGE, fake_file("app/utils/__init__.py"), money]
    assert ("app/utils/money.py", "app/payment.py") in links(*files)


def test_outside_imports_are_ignored() -> None:
    orders = fake_file(
        "app/orders.py",
        imp("decimal", "Decimal"),  # standard library
        imp("requests"),  # from PyPI
        imp("app.missing", "x"),  # not in this repo
        imp("", "x", level=5),  # climbs above the repo root
    )
    assert links(*PACKAGE, orders) == set()


# --- graph and impact ----------------------------------------------------------------------


def test_changing_payment_flags_orders_direct_and_checkout_indirect() -> None:
    files = [
        fake_file("app/payment.py"),
        fake_file("app/orders.py", imp("app.payment", "charge", line=3)),
        fake_file("app/checkout.py", imp("app.orders", "place_order", line=1)),
    ]
    graph = build_import_graph(files)
    assert graph.number_of_nodes() == 3
    assert graph.number_of_edges() == 2

    direct, indirect = find_affected_files(graph, ["app/payment.py"])
    assert (direct.dependent_path, direct.changed_path) == ("app/orders.py", "app/payment.py")
    assert (direct.depth, direct.relation) == (1, EdgeRelation.DIRECT)
    assert ("app/orders.py", 3) in direct.evidence
    assert (indirect.dependent_path, indirect.depth) == ("app/checkout.py", 2)
    assert indirect.relation == EdgeRelation.INDIRECT
    assert ("app/checkout.py", 1) in indirect.evidence


def test_test_files_are_not_listed_as_affected() -> None:
    files = [
        fake_file("app/payment.py"),
        fake_file("tests/test_payment.py", imp("app.payment", "charge")),
    ]
    assert find_affected_files(build_import_graph(files), ["app/payment.py"]) == []


def test_a_file_is_counted_once_at_its_nearest_depth() -> None:
    # checkout imports payment directly AND through orders: it is direct, not both.
    files = [
        fake_file("app/payment.py"),
        fake_file("app/orders.py", imp("app.payment")),
        fake_file("app/checkout.py", imp("app.orders"), imp("app.payment")),
    ]
    found = find_affected_files(build_import_graph(files), ["app/payment.py"])
    assert sorted((f.dependent_path, f.depth) for f in found) == [
        ("app/checkout.py", 1),
        ("app/orders.py", 1),
    ]


def test_depth_is_capped_and_changed_files_are_skipped() -> None:
    # d -> c -> b -> a: changing a reaches b (1) and c (2), never d (3).
    files = [
        fake_file("a.py"),
        fake_file("b.py", imp("a")),
        fake_file("c.py", imp("b")),
        fake_file("d.py", imp("c")),
    ]
    graph = build_import_graph(files)
    assert [f.dependent_path for f in find_affected_files(graph, ["a.py"])] == ["b.py", "c.py"]
    # b changed too: it is in the PR already, so it is not listed. d is now 2 hops from b.
    found = find_affected_files(graph, ["a.py", "b.py"])
    assert [(f.dependent_path, f.changed_path) for f in found] == [
        ("c.py", "b.py"),
        ("d.py", "b.py"),
    ]


def test_import_cycles_do_not_loop_forever() -> None:
    files = [fake_file("a.py", imp("b")), fake_file("b.py", imp("a"))]
    found = find_affected_files(build_import_graph(files), ["a.py"])
    assert [f.dependent_path for f in found] == ["b.py"]


def test_unknown_changed_files_are_ignored() -> None:
    graph = build_import_graph([fake_file("a.py")])
    assert find_affected_files(graph, ["README.md", "gone.py"]) == []


# --- test matcher --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("tests/test_payment.py", True),
        ("app/payment_test.py", True),
        ("test_payment.py", True),
        ("conftest.py", True),
        ("tests/helpers.py", True),
        ("app/payment.py", False),
        ("app/testing_tools.py", False),
    ],
)
def test_is_test_file(path: str, expected: bool) -> None:
    assert is_test_file(path) is expected


PATHS = ["app/payment.py", "app/checkout.py", "tests/test_payment.py", "tests/test_flow.py"]


def test_match_by_name_and_by_change() -> None:
    result = match_tests("app/payment.py", PATHS, set(), set())
    assert (result.match, result.test_path) == (TestMatch.TEST_EXISTS, "tests/test_payment.py")
    result = match_tests("app/payment.py", PATHS, {"tests/test_payment.py"}, set())
    assert (result.match, result.test_path) == (TestMatch.TEST_CHANGED, "tests/test_payment.py")


def test_match_by_import() -> None:
    # tests/test_flow.py has another name but imports checkout, so it covers it.
    result = match_tests("app/checkout.py", PATHS, set(), {"tests/test_flow.py"})
    assert (result.match, result.test_path) == (TestMatch.TEST_EXISTS, "tests/test_flow.py")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("app/checkout.py", TestMatch.NO_TEST_FOUND),
        ("tests/test_payment.py", TestMatch.NOT_APPLICABLE),
        ("app/__init__.py", TestMatch.NOT_APPLICABLE),
        ("README.md", TestMatch.NOT_APPLICABLE),
    ],
)
def test_no_test_and_not_applicable(path: str, expected: TestMatch) -> None:
    assert match_tests(path, PATHS, set(), set()).match == expected


# --- the whole report on the Day 5 sample repo --------------------------------------------


def test_sample_repo_report() -> None:
    report = analyze_impact(SAMPLE_REPO, ["app/payment.py"])
    assert (report.files_in_graph, report.imports_in_graph) == (6, 3)
    [changed] = report.changed
    assert changed.parsed.status == ParseStatus.PARSED
    assert changed.tests.match == TestMatch.TEST_EXISTS
    assert changed.tests.test_path == "tests/test_payment.py"
    assert [(f.dependent_path, f.relation) for f in report.impacts] == [
        ("app/orders.py", EdgeRelation.DIRECT),
        ("app/checkout.py", EdgeRelation.INDIRECT),
    ]


def test_sample_repo_report_for_untested_and_removed_files() -> None:
    report = analyze_impact(SAMPLE_REPO, ["app/checkout.py", "app/gone.py"])
    checkout, gone = report.changed
    assert checkout.tests.match == TestMatch.NO_TEST_FOUND
    assert gone.parsed.status == ParseStatus.SKIPPED
    assert report.impacts == []
