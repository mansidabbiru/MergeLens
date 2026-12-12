"""What the analysis endpoints return."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import (
    AnalysisStatus,
    Basis,
    ChangeType,
    EdgeRelation,
    ParseStatus,
    RecommendationKind,
    RiskCategory,
    Severity,
    TestMatch,
)


class AnalysisSummary(BaseModel):
    """Enough to poll: status and stage while running, the score once done."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    pull_request_id: int
    head_sha: str
    status: AnalysisStatus
    stage: str | None
    risk_score: int | None
    risk_category: RiskCategory | None
    scoring_version: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class FactorOut(BaseModel):
    key: str
    weight: float
    score: int
    points: float
    available: bool
    detail: str
    raw: dict[str, Any]


class ChangedFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    path: str
    change_type: ChangeType
    language: str | None
    additions: int
    deletions: int
    parse_status: ParseStatus
    max_complexity: int | None
    functions_changed: int
    test_match: TestMatch
    matched_test_path: str | None


class DependencyEdgeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    changed_path: str
    dependent_path: str
    relation: EdgeRelation
    depth: int
    evidence: str | None


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule_id: str
    severity: Severity
    message: str
    path: str
    start_line: int
    end_line: int
    evidence: str | None
    fingerprint: str


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: RecommendationKind
    title: str
    body: str
    basis: Basis  # "evidence": cites our own findings/edges; "suggestion": the AI's idea
    evidence_refs: list[dict[str, str]] | None  # [{"id": "F1", "label": "eval-exec at a.py:17"}]


class AnalysisDetail(AnalysisSummary):
    partial: bool  # some factor had no data: show a "Partial data" badge
    factors: list[FactorOut]
    scan_error: str | None
    scan_warnings: list[str]
    changed_files: list[ChangedFileOut]
    dependency_edges: list[DependencyEdgeOut]
    findings: list[FindingOut]
    # The AI review (Day 10). ai_status: ok, unavailable, rate_limited or failed; None while
    # it has not run yet. ai_message explains a missing review in plain words.
    summary: str | None
    ai_status: str | None
    ai_message: str | None
    recommendations: list[RecommendationOut]
