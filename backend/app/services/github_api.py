"""A small client for GitHub's REST API, called with the signed-in user's token.

It handles the four things every GitHub integration has to get right:
- pagination: lists come 100 at a time; the `Link` header points at the next page
- rate limits: GitHub answers 403 or 429; we turn that into our own 429 with Retry-After
- timeouts: the HTTP client gives up after 10 seconds (see deps.get_http_client)
- 401 and 404: a revoked token signs the user out; a missing repo becomes our 404
"""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import httpx2

from app.config import Settings
from app.errors import NotFoundError, RateLimitedError, UnauthorizedError, UpstreamError

logger = logging.getLogger(__name__)

API_VERSION = "2022-11-28"
PER_PAGE = 100  # the most GitHub allows, so the fewest requests
MAX_PAGES = 10  # at most 1,000 items per list: bounded even on a huge organization


class GitHubApi:
    def __init__(
        self,
        settings: Settings,
        http: httpx2.Client,
        token_provider: Callable[[], str],
        on_unauthorized: Callable[[], None] | None = None,
    ) -> None:
        self._base_url = settings.github_api_url
        self._http = http
        # The token is fetched (and refreshed if needed) only when the first request is made,
        # so routes that end up reading only the database never touch the token.
        self._token_provider = token_provider
        self._token: str | None = None
        self._on_unauthorized = on_unauthorized

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self._request(f"{self._base_url}{path}", params).json()

    def paginate(
        self, path: str, params: dict[str, Any] | None = None, items_key: str | None = None
    ) -> Iterator[dict[str, Any]]:
        """Yield every item of a list endpoint, page by page.

        Most endpoints return a JSON list. A few wrap it, e.g. /user/installations returns
        {"total_count": 2, "installations": [...]}: pass items_key="installations" for those.
        """
        url: str = f"{self._base_url}{path}"
        query: dict[str, Any] | None = {"per_page": PER_PAGE, **(params or {})}
        for _ in range(MAX_PAGES):
            response = self._request(url, query)
            data = response.json()
            yield from data[items_key] if items_key else data
            next_url = response.links.get("next", {}).get("url")
            if not next_url:
                return
            url, query = next_url, None  # the next link already carries every query parameter
        logger.warning("Stopped after %d pages of %s", MAX_PAGES, path)

    @contextmanager
    def stream(self, path: str) -> Iterator[httpx2.Response]:
        """Open a large download (e.g. a tarball) without loading it into memory.

        GitHub answers tarball requests with a redirect to codeload.github.com; we follow
        it. httpx drops our Authorization header on that cross-site hop, which is what we
        want: the redirect URL carries its own short-lived token.
        """
        try:
            with self._http.stream(
                "GET", f"{self._base_url}{path}", headers=self._headers(), follow_redirects=True
            ) as response:
                self._raise_for_status(response)
                yield response
        except httpx2.TimeoutException as exc:
            raise UpstreamError("GitHub took too long to answer. Try again.") from exc
        except httpx2.HTTPError as exc:
            raise UpstreamError("GitHub is unreachable. Try again.") from exc

    def _headers(self) -> dict[str, str]:
        if self._token is None:
            self._token = self._token_provider()
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        }

    def _request(self, url: str, params: dict[str, Any] | None) -> httpx2.Response:
        try:
            response = self._http.get(url, params=params, headers=self._headers())
        except httpx2.TimeoutException as exc:
            raise UpstreamError("GitHub took too long to answer. Try again.") from exc
        except httpx2.HTTPError as exc:
            raise UpstreamError("GitHub is unreachable. Try again.") from exc
        self._raise_for_status(response)
        return response

    def _raise_for_status(self, response: httpx2.Response) -> None:
        status = response.status_code
        if status < 300:
            return
        if status == 401:
            # The token was revoked (the user removed the App, or GitHub expired it).
            if self._on_unauthorized:
                self._on_unauthorized()
            raise UnauthorizedError("GitHub access was revoked. Please sign in again.")
        if status in (403, 429):
            retry_after = _retry_after(response)
            if retry_after is not None:
                raise RateLimitedError(
                    "GitHub's rate limit was reached. Try again in a few minutes.", retry_after
                )
            raise UpstreamError(
                "GitHub refused the request. Check the App's permissions.",
                {"github_status": status},
            )
        if status == 404:
            raise NotFoundError("Not found on GitHub, or MergeLens has no access to it.")
        raise UpstreamError(f"GitHub returned {status}.", {"github_status": status})


def _retry_after(response: httpx2.Response) -> int | None:
    """Seconds to wait if this 403/429 is a rate limit, otherwise None.

    GitHub has two kinds: the hourly limit (x-ratelimit-remaining is 0 and x-ratelimit-reset
    is when it resets) and the "secondary" limit for bursts (a Retry-After header).
    """
    headers = response.headers
    if headers.get("retry-after", "").isdigit():
        return max(1, int(headers["retry-after"]))
    if headers.get("x-ratelimit-remaining") == "0":
        reset_at = int(headers.get("x-ratelimit-reset", "0"))
        return max(1, reset_at - int(time.time()))
    return None
