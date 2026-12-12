"""A stand-in for github.com used by the tests: no network, fully predictable."""

import base64
import hashlib
import time
from typing import Any
from urllib.parse import parse_qs

import httpx2

GITHUB_USER = {
    "id": 9001,
    "login": "octo-mansi",
    "name": "Mansi",
    "avatar_url": "https://avatars.example/9001",
}

PAGE_SIZE = 2  # tiny pages, so every list test also exercises pagination
INSTALLATION_ID = 111


def make_repo(github_id: int, name: str, private: bool = False) -> dict[str, Any]:
    return {
        "id": github_id,
        "name": name,
        "full_name": f"octo-mansi/{name}",
        "owner": {"login": "octo-mansi"},
        "private": private,
        "default_branch": "main",
        "html_url": f"https://github.com/octo-mansi/{name}",
    }


def make_pr(number: int, state: str = "open", merged: bool = False) -> dict[str, Any]:
    return {
        "id": 7000 + number,
        "number": number,
        "title": f"Scenario {number}",
        "user": {"login": "octo-mansi"},
        "state": state,
        "merged_at": "2026-12-09T10:00:00Z" if merged else None,
        "head": {"sha": f"{number:040d}", "ref": f"scenario-{number}"},
        "base": {"ref": "main"},
        "html_url": f"https://github.com/octo-mansi/mergelens-demo/pull/{number}",
        "created_at": "2026-12-01T09:00:00Z",
        "updated_at": f"2026-12-0{number}T09:00:00Z",
    }


class FakeGitHub:
    def __init__(self) -> None:
        self.expected_challenge: str | None = None
        self.token_counter = 0
        self.revoked = False
        self.rate_limited = False
        self.requests: list[httpx2.Request] = []
        self.tarball = b""  # what codeload.github.com serves for any commit
        self.pr_files: dict[int, list[dict[str, Any]]] = {}  # PR number -> its changed files
        self.repos = [
            make_repo(501, "mergelens-demo"),
            make_repo(502, "MergeLens"),
            make_repo(503, "private-notes", private=True),
        ]
        self.pulls = [
            make_pr(1),
            make_pr(2),
            make_pr(3),
            make_pr(4, state="closed", merged=True),
            make_pr(5, state="closed"),
        ]

    def api_paths(self) -> list[str]:
        """The REST API paths called so far (sign-in requests left out)."""
        return [r.url.path for r in self.requests if r.url.host == "api.github.com"]

    def client(self) -> httpx2.Client:
        return httpx2.Client(transport=httpx2.MockTransport(self.handle))

    def _tokens(self) -> dict[str, Any]:
        self.token_counter += 1
        return {
            "access_token": f"ghu_test{self.token_counter}",
            "expires_in": 28800,
            "refresh_token": f"ghr_test{self.token_counter}",
            "refresh_token_expires_in": 15897600,
            "token_type": "bearer",
            "scope": "",
        }

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if request.url.path == "/login/oauth/access_token":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            if form.get("grant_type") == "refresh_token":
                if self.revoked or not form["refresh_token"].startswith("ghr_"):
                    return httpx2.Response(200, json={"error": "bad_refresh_token"})
                return httpx2.Response(200, json=self._tokens())
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
            if form["code"] != "good-code" or challenge != self.expected_challenge:
                return httpx2.Response(200, json={"error": "bad_verification_code"})
            return httpx2.Response(200, json=self._tokens())
        if request.url.host == "codeload.github.com":
            return httpx2.Response(200, content=self.tarball)
        return self._api(request)

    def _api(self, request: httpx2.Request) -> httpx2.Response:
        if self.revoked:
            return httpx2.Response(401, json={"message": "Bad credentials"})
        if self.rate_limited:
            reset = int(time.time()) + 120
            headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)}
            return httpx2.Response(403, json={"message": "rate limit"}, headers=headers)
        path = request.url.path
        if path == "/user":
            return httpx2.Response(200, json=GITHUB_USER)
        if path == "/user/installations":
            installations = [{"id": INSTALLATION_ID, "account": {"login": "octo-mansi"}}]
            return self._page(request, installations, "installations")
        if path == f"/user/installations/{INSTALLATION_ID}/repositories":
            return self._page(request, self.repos, "repositories")
        if path == "/repos/octo-mansi/mergelens-demo/pulls":
            return self._page(request, self.pulls)
        if path.startswith("/repos/octo-mansi/mergelens-demo/pulls/") and path.endswith("/files"):
            number = int(path.split("/")[-2])
            return self._page(request, self.pr_files.get(number, []))
        if path.startswith("/repos/octo-mansi/mergelens-demo/pulls/"):
            number = int(path.rsplit("/", 1)[1])
            pr = next((p for p in self.pulls if p["number"] == number), None)
            if pr is None:
                return httpx2.Response(404, json={"message": "Not Found"})
            return httpx2.Response(
                200, json={**pr, "additions": 40, "deletions": 3, "changed_files": 2}
            )
        if path.startswith("/repos/octo-mansi/mergelens-demo/tarball/"):
            # Like GitHub: a redirect to a short-lived download URL on another host.
            sha = path.rsplit("/", 1)[1]
            location = f"https://codeload.github.com/octo-mansi/mergelens-demo/legacy.tar.gz/{sha}"
            return httpx2.Response(302, headers={"Location": location})
        if path.startswith("/repos/") and path.endswith("/pulls"):
            return self._page(request, [])
        return httpx2.Response(404, json={"message": "Not Found"})

    def _page(
        self, request: httpx2.Request, items: list[dict[str, Any]], key: str | None = None
    ) -> httpx2.Response:
        """Serve one page and, like GitHub, a Link header pointing at the next one."""
        page = int(request.url.params.get("page", "1"))
        chunk = items[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
        headers = {}
        if page * PAGE_SIZE < len(items):
            next_url = request.url.copy_set_param("page", str(page + 1))
            headers["Link"] = f'<{next_url}>; rel="next"'
        body: Any = {"total_count": len(items), key: chunk} if key else chunk
        return httpx2.Response(200, json=body, headers=headers)
