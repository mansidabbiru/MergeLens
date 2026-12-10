"""Fixed sets of values used by the models. StrEnum values are what is stored in the database."""

from enum import StrEnum


class AnalysisStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class RiskCategory(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ChangeType(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"
    RENAMED = "renamed"


class ParseStatus(StrEnum):
    PARSED = "parsed"
    PARTIAL = "partial"  # the file had syntax errors; some structure was still extracted
    UNSUPPORTED = "unsupported"  # not a Python file: listed, never scored as safe
    SKIPPED = "skipped"  # too large, binary, or removed


class TestMatch(StrEnum):
    __test__ = False  # tells pytest this is not a test class

    TEST_CHANGED = "test_changed"  # a matching test file also changed in this PR
    TEST_EXISTS = "test_exists"  # a matching test exists but did not change
    NO_TEST_FOUND = "no_test_found"
    NOT_APPLICABLE = "not_applicable"  # e.g. the file is itself a test


class EdgeRelation(StrEnum):
    DIRECT = "direct"  # the dependent file imports the changed file
    INDIRECT = "indirect"  # depth 2: imports a file that imports the changed file
    NAME_MATCH = "name_match"  # mentions a changed function's name; unconfirmed


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class RecommendationKind(StrEnum):
    SUMMARY = "summary"
    RISK_EXPLANATION = "risk_explanation"
    AFFECTED_MODULE = "affected_module"
    SUGGESTED_TEST = "suggested_test"
    REVIEW_ACTION = "review_action"


class Basis(StrEnum):
    EVIDENCE = "evidence"  # points at a finding or edge that our engine computed
    SUGGESTION = "suggestion"  # the model's own idea, shown differently in the UI
