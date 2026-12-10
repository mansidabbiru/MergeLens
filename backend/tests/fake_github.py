"""A stand-in for github.com used by the tests: no network, fully predictable."""

import base64
import hashlib
from typing import Any
from urllib.parse import parse_qs

import httpx2

GITHUB_USER = {
    "id": 9001,
    "login": "octo-mansi",
    "name": "Mansi",
    "avatar_url": "https://avatars.example/9001",
}


class FakeGitHub:
    def __init__(self) -> None:
        self.expected_challenge: str | None = None
        self.token_counter = 0
        self.revoked = False
        self.requests: list[httpx2.Request] = []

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
        if request.url.path == "/user":
            if self.revoked:
                return httpx2.Response(401, json={"message": "Bad credentials"})
            return httpx2.Response(200, json=GITHUB_USER)
        return httpx2.Response(404)
