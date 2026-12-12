"""The Tree-sitter parser and complexity counter, on the sample repo in tests/fixtures."""

from pathlib import Path

import pytest

from app.analysis.parsing.files import parse_repo_file, python_files
from app.analysis.parsing.python_parser import parse_python
from app.analysis.types import ParsedFile
from app.models.enums import ParseStatus

SAMPLE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"


def parse(rel_path: str) -> ParsedFile:
    return parse_repo_file(SAMPLE_REPO, rel_path)


def complexity_of(source: str) -> int:
    return parse_python("x.py", source.encode()).functions[0].complexity


def test_functions_classes_and_methods() -> None:
    parsed = parse("app/payment.py")

    assert parsed.status == ParseStatus.PARSED
    assert [f.qualified_name for f in parsed.functions] == [
        "charge",
        "refund",
        "round_money",
        "PaymentGateway.__init__",
        "PaymentGateway.pay",
    ]
    assert [c.name for c in parsed.classes] == ["PaymentGateway"]
    charge = parsed.functions[0]
    assert (charge.start_line, charge.end_line) == (9, 14)


def test_complexity_counts_each_branch() -> None:
    by_name = {f.name: f.complexity for f in parse("app/payment.py").functions}

    assert by_name["charge"] == 3  # 1 + if + conditional expression
    assert by_name["refund"] == 5  # 1 + for + except + if + and
    assert by_name["round_money"] == 1
    assert parse("app/payment.py").max_complexity == 5


IF_ELIF_ELSE = """
def f(x):
    if x:
        pass
    elif x > 1:
        pass
    else:
        pass
"""

MATCH = """
def f(x):
    match x:
        case 1:
            pass
        case _:
            pass
"""


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("def f():\n    return 1\n", 1),
        (IF_ELIF_ELSE, 3),  # else is not a decision: it is the path you get otherwise
        ("def f(a, b, c):\n    return a and b or c\n", 3),
        ("def f(x):\n    while x:\n        x -= 1\n", 2),
        (MATCH, 3),
    ],
)
def test_complexity_rules(source: str, expected: int) -> None:
    assert complexity_of(source) == expected


def test_nested_function_is_measured_on_its_own() -> None:
    functions = parse("app/checkout.py").functions

    assert [(f.qualified_name, f.complexity) for f in functions] == [
        ("checkout", 1),  # the comprehension inside non_empty does not count here
        ("checkout.non_empty", 3),  # 1 + for + if in the comprehension
    ]


def test_calls_are_recorded_per_function() -> None:
    functions = {f.name: f for f in parse("app/orders.py").functions}

    assert functions["place_order"].calls == ("sum", "Decimal", "charge")
    assert functions["cancel"].calls == ("payment.refund", "Decimal")
    checkout = {f.name: f for f in parse("app/checkout.py").functions}["checkout"]
    assert checkout.calls == ("place_order", "non_empty")


def test_imports_absolute_and_relative() -> None:
    imports = [(i.module, i.names, i.level) for i in parse("app/orders.py").imports]

    assert imports == [
        ("decimal", ("Decimal",), 0),
        ("app.payment", ("charge",), 0),
        ("", ("payment",), 1),  # from . import payment
    ]


def test_import_forms() -> None:
    source = b"import os, app.payment as pay\nfrom ..pkg.mod import (a, b as c)\nfrom m import *\n"

    imports = [(i.module, i.names, i.level) for i in parse_python("x.py", source).imports]

    assert imports == [
        ("os", (), 0),
        ("app.payment", (), 0),
        ("pkg.mod", ("a", "b"), 2),
        ("m", ("*",), 0),
    ]


def test_broken_file_is_partial_not_a_crash() -> None:
    parsed = parse("app/broken.py")

    assert parsed.status == ParseStatus.PARTIAL
    assert parsed.error is not None and "line" in parsed.error
    assert "still_found" in [f.name for f in parsed.functions]


def test_files_that_are_not_parsed() -> None:
    assert parse("README.md").status == ParseStatus.UNSUPPORTED
    assert parse("app/missing.py").status == ParseStatus.SKIPPED


def test_large_and_binary_files_are_skipped(tmp_path: Path) -> None:
    (tmp_path / "big.py").write_bytes(b"x = 1\n" * 200_000)
    (tmp_path / "blob.py").write_bytes(b"\x00\x01binary")

    assert parse_repo_file(tmp_path, "big.py").status == ParseStatus.SKIPPED
    assert parse_repo_file(tmp_path, "blob.py").status == ParseStatus.SKIPPED


def test_python_files_lists_the_repo_with_forward_slashes() -> None:
    assert list(python_files(SAMPLE_REPO)) == [
        "app/__init__.py",
        "app/broken.py",
        "app/checkout.py",
        "app/orders.py",
        "app/payment.py",
        "tests/test_payment.py",
    ]
