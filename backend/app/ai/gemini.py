"""Calls Gemini and returns a validated AiReview, or raises AiUnavailable with a reason.

Every way this can go wrong ends in AiUnavailable, never in a failed analysis:
- no API key configured            -> status "unavailable"
- free-tier limit reached (429)     -> status "rate_limited"
- timeout, server error, bad answer -> status "failed"
"""

import logging
from dataclasses import dataclass
from typing import Protocol

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.ai.prompt import SYSTEM_INSTRUCTION, EvidenceBundle
from app.ai.schemas import AiReview
from app.config import Settings

logger = logging.getLogger(__name__)


class AiUnavailable(Exception):
    def __init__(self, status: str, message: str) -> None:
        super().__init__(message)
        self.status = status  # stored in analyses.ai_status
        self.message = message  # shown in the report


class Reviewer(Protocol):
    def review(self, bundle: EvidenceBundle) -> AiReview: ...


@dataclass
class GeminiReviewer:
    settings: Settings

    def review(self, bundle: EvidenceBundle) -> AiReview:
        api_key = self.settings.gemini_api_key.get_secret_value()
        if not api_key:
            raise AiUnavailable("unavailable", "AI review is off: no Gemini API key is set.")
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(self.settings.gemini_timeout_seconds * 1000)  # milliseconds
            ),
        )
        try:
            response = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=bundle.to_prompt(),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    response_json_schema=AiReview.model_json_schema(),
                    temperature=0.2,  # explanations should be steady, not creative
                    max_output_tokens=4096,
                ),
            )
        except errors.ClientError as exc:
            if exc.code == 429:
                raise AiUnavailable(
                    "rate_limited",
                    "Gemini's free-tier limit was reached. Analyze again in a minute.",
                ) from exc
            logger.warning("Gemini refused the request: %s", exc.code)
            raise AiUnavailable("failed", f"Gemini refused the request ({exc.code}).") from exc
        except errors.APIError as exc:
            logger.warning("Gemini error: %s", exc.code)
            raise AiUnavailable("failed", "Gemini is unavailable right now.") from exc
        except Exception as exc:  # timeouts and network errors come from the HTTP library
            logger.warning("Gemini call failed: %s", type(exc).__name__)
            raise AiUnavailable("failed", "Gemini did not answer in time.") from exc

        try:
            return AiReview.model_validate_json(response.text or "")
        except ValidationError as exc:
            raise AiUnavailable(
                "failed", "Gemini's answer was not in the expected format."
            ) from exc
