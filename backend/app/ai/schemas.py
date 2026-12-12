"""The shape Gemini must answer in. Pydantic turns it into a JSON schema for the request
(response_json_schema), and validates the answer against it afterwards: the schema guides
the model, but only our own validation is trusted.
"""

from typing import Literal

from pydantic import BaseModel, Field

Basis = Literal["evidence", "suggestion"]


class ReviewItem(BaseModel):
    title: str = Field(description="A short headline, at most 12 words.", max_length=200)
    body: str = Field(
        description="Two or three plain sentences for a reviewer. No markdown.", max_length=1200
    )
    basis: Basis = Field(
        description=(
            '"evidence" if this item is directly about items in the bundle, and then '
            '"evidence_ids" must list them; "suggestion" for your own idea or advice.'
        )
    )
    evidence_ids: list[str] = Field(
        default_factory=list,
        description='Ids from the bundle this item is based on, e.g. ["F1", "E2"].',
    )


class AiReview(BaseModel):
    summary: str = Field(
        description="What this pull request changes and why it got this score, in 2-4 sentences.",
        max_length=1500,
    )
    risk_explanation: list[ReviewItem] = Field(
        description="The main reasons for the risk score, most important first. At most 4.",
    )
    affected_modules: list[ReviewItem] = Field(
        description="Which dependent files a reviewer should look at, and why. At most 4.",
    )
    suggested_tests: list[ReviewItem] = Field(
        description="Tests worth adding or updating for this change. At most 4.",
    )
    review_actions: list[ReviewItem] = Field(
        description="Concrete things the reviewer should check before merging. At most 4.",
    )
