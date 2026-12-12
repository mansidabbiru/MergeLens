"""Runs the AI review for a finished analysis and saves it as Recommendation rows.

Called by the background job after the results are saved. It never raises: if anything
fails, the analysis keeps its score and report, and ai_status says why there is no AI part.
"""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gemini import AiUnavailable, Reviewer
from app.ai.prompt import EvidenceBundle, build_evidence_bundle
from app.ai.schemas import AiReview, ReviewItem
from app.models import Analysis, ChangedFile, DependencyEdge, Finding, PullRequest, Recommendation
from app.models.enums import Basis, RecommendationKind

logger = logging.getLogger(__name__)

MAX_ITEMS = 4  # per section, whatever the model returns
SECTIONS = [
    ("risk_explanation", RecommendationKind.RISK_EXPLANATION),
    ("affected_modules", RecommendationKind.AFFECTED_MODULE),
    ("suggested_tests", RecommendationKind.SUGGESTED_TEST),
    ("review_actions", RecommendationKind.REVIEW_ACTION),
]
SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


def load_bundle(db: Session, analysis: Analysis) -> EvidenceBundle:
    pr = db.get_one(PullRequest, analysis.pull_request_id)
    files = list(
        db.scalars(
            select(ChangedFile)
            .where(ChangedFile.analysis_id == analysis.id)
            .order_by(ChangedFile.path)
        )
    )
    edges = list(
        db.scalars(
            select(DependencyEdge)
            .where(DependencyEdge.analysis_id == analysis.id)
            .order_by(DependencyEdge.depth, DependencyEdge.dependent_path)
        )
    )
    findings = sorted(
        db.scalars(select(Finding).where(Finding.analysis_id == analysis.id)),
        key=lambda f: (SEVERITY_ORDER[f.severity.value], f.path, f.start_line),
    )
    return build_evidence_bundle(analysis, pr, files, edges, findings)


def checked_item(item: ReviewItem, bundle: EvidenceBundle) -> tuple[Basis, list[dict[str, str]]]:
    """Keep only citations that exist in the bundle. "Evidence" with nothing real behind it
    is shown as a suggestion instead: the UI never presents an AI claim as our finding."""
    refs = [
        {"id": ref, "label": bundle.labels[ref]}
        for ref in dict.fromkeys(item.evidence_ids)
        if ref in bundle.labels
    ]
    if item.basis == "evidence" and refs:
        return Basis.EVIDENCE, refs
    return Basis.SUGGESTION, refs


def save_review(db: Session, analysis: Analysis, review: AiReview, bundle: EvidenceBundle) -> None:
    analysis.summary = review.summary.strip()
    for field, kind in SECTIONS:
        items: list[ReviewItem] = getattr(review, field)
        for position, item in enumerate(items[:MAX_ITEMS]):
            basis, refs = checked_item(item, bundle)
            db.add(
                Recommendation(
                    analysis_id=analysis.id,
                    kind=kind,
                    title=item.title.strip()[:300],
                    body=item.body.strip(),
                    basis=basis,
                    evidence_refs=refs,
                    position=position,
                )
            )


def run_ai_review(db: Session, analysis: Analysis, reviewer: Reviewer) -> None:
    try:
        bundle = load_bundle(db, analysis)
        review = reviewer.review(bundle)
        save_review(db, analysis, review, bundle)
        analysis.ai_status = "ok"
    except AiUnavailable as exc:
        logger.info("No AI review for analysis %s: %s", analysis.id, exc.message)
        analysis.ai_status = exc.status
    except Exception:
        logger.exception("AI review of analysis %s failed", analysis.id)
        analysis.ai_status = "failed"


# What the report says when there is no AI part, by analyses.ai_status.
AI_STATUS_MESSAGES = {
    "unavailable": "AI review is off: no Gemini API key is set on the server.",
    "rate_limited": "Gemini's free-tier limit was reached. Analyze again in a minute.",
    "failed": "The AI review could not be generated this time. Analyze again to retry.",
}
