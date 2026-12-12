"""Every number the risk score uses, in one place. Changing any of them changes what a
score means, so bump SCORING_VERSION too: old analyses keep the version they were scored with.
"""

SCORING_VERSION = "1.0.0"

# Weights add up to 1.0. The order here is the order the report shows.
WEIGHTS = {
    "changed_files": 0.15,
    "dependencies": 0.25,
    "complexity": 0.20,
    "static_analysis": 0.25,
    "tests": 0.15,
}

# A factor with no data scores this, marked unavailable: unknown code is never called safe.
MISSING_DATA_SCORE = 50

# Changed files: average of min(100, files x 8) and min(100, lines / 10).
POINTS_PER_FILE = 8
LINES_PER_POINT = 10

# Dependencies: direct dependents count 1, indirect (two hops) 0.5; then x 12, capped at 100.
DEPENDENT_WEIGHT = {1: 1.0, 2: 0.5}
POINTS_PER_DEPENDENT = 12

# Complexity: 0 at or below LOW, 100 at or above HIGH, a straight line in between.
COMPLEXITY_LOW = 5
COMPLEXITY_HIGH = 20

# Static analysis: points per finding by severity, at most N findings per rule, capped at 100.
SEVERITY_POINTS = {"error": 40, "warning": 15, "info": 5}
MAX_FINDINGS_PER_RULE = 2

# Tests, per changed source file: its test changed, a test exists, no test found.
TEST_POINTS = {"test_changed": 0, "test_exists": 50, "no_test_found": 100}

# Categories by total score: up to 30 low, up to 60 medium, up to 80 high, above critical.
CATEGORY_LIMITS = [(30, "low"), (60, "medium"), (80, "high"), (100, "critical")]
