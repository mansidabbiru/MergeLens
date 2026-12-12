"""Match changed Python files to likely tests without executing repository code."""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.models.enums import TestMatch


@dataclass(frozen=True)
class TestMatchResult:
    match: TestMatch
    test_path: str | None = None


def is_test_file(path: str) -> bool:
    """Recognize common test file names, test directories and pytest support files."""
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    name = parts[-1] if parts else ""
    return (
        "tests" in parts
        or name == "conftest.py"
        or name.startswith("test_") and name.endswith(".py")
        or name.endswith("_test.py")
    )


def match_tests(
    changed_path: str,
    all_paths: Iterable[str],
    changed_test_paths: set[str],
    tests_that_import: set[str],
) -> TestMatchResult:
    """Find a changed, importing or name-matched test for one changed file."""
    if (
        is_test_file(changed_path)
        or PurePosixPath(changed_path).name == "__init__.py"
        or not changed_path.endswith(".py")
    ):
        return TestMatchResult(TestMatch.NOT_APPLICABLE)

    test_paths = sorted(path for path in all_paths if is_test_file(path))
    stem = PurePosixPath(changed_path).stem
    expected_names = {f"test_{stem}.py", f"{stem}_test.py"}

    for test_path in test_paths:
        if (
            test_path in changed_test_paths
            and PurePosixPath(test_path).name in expected_names
        ):
            return TestMatchResult(TestMatch.TEST_CHANGED, test_path)

    for test_path in test_paths:
        if test_path in tests_that_import:
            match = (
                TestMatch.TEST_CHANGED
                if test_path in changed_test_paths
                else TestMatch.TEST_EXISTS
            )
            return TestMatchResult(
                match,
                test_path,
            )

    for test_path in test_paths:
        if PurePosixPath(test_path).name in expected_names:
            match = (
                TestMatch.TEST_CHANGED
                if test_path in changed_test_paths
                else TestMatch.TEST_EXISTS
            )
            return TestMatchResult(
                match,
                test_path,
            )

    return TestMatchResult(TestMatch.NO_TEST_FOUND)


