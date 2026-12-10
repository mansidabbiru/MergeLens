"""Sign in with GitHub, see who is signed in, sign out.

Flow: /login sends the browser to GitHub with a random `state` and a PKCE challenge, both
remembered in a short-lived cookie. GitHub sends the browser back to /callback with a
`code`. We check `state`, swap the code for tokens, store them encrypted, start a session
and send the browser to the dashboard. The tokens never reach the browser.
"""

import json
import logging
import secrets

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import AppSettings, Cipher, CurrentUser, DbSession, OAuthClient
from app.errors import UnauthorizedError, UpstreamError
from app.schemas.user import UserOut
from app.services import auth_service
from app.services.github_oauth import OAuthError, new_pkce_pair, new_state

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

OAUTH_COOKIE = "mergelens_oauth"
OAUTH_COOKIE_MAX_AGE = 600  # the user has 10 minutes to finish signing in on GitHub


@router.get("/github/login")
def github_login(settings: AppSettings, oauth: OAuthClient) -> RedirectResponse:
    if not settings.github_client_id:
        raise UpstreamError("GitHub sign-in is not configured (GITHUB_CLIENT_ID is empty)")
    state = new_state()
    verifier, challenge = new_pkce_pair()
    response = RedirectResponse(oauth.authorize_url(state, challenge), status_code=302)
    response.set_cookie(
        OAUTH_COOKIE,
        json.dumps({"state": state, "verifier": verifier}),
        max_age=OAUTH_COOKIE_MAX_AGE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",  # sent on GitHub's top-level redirect back to us
        path="/api/auth",
    )
    return response


def _back_to_login(settings: AppSettings, error: str) -> RedirectResponse:
    response = RedirectResponse(f"{settings.frontend_url}/login?error={error}", status_code=302)
    response.delete_cookie(OAUTH_COOKIE, path="/api/auth")
    return response


@router.get("/github/callback")
def github_callback(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    oauth: OAuthClient,
    cipher: Cipher,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    if error:  # the user clicked "Cancel" on GitHub
        return _back_to_login(settings, "access_denied")

    try:
        saved = json.loads(request.cookies.get(OAUTH_COOKIE, ""))
    except json.JSONDecodeError:
        saved = None
    # The state check: this callback must answer a login that started in this browser.
    if (
        not saved
        or not code
        or not state
        or not secrets.compare_digest(state, str(saved.get("state", "")))
    ):
        return _back_to_login(settings, "invalid_state")

    try:
        tokens = oauth.exchange_code(code, saved["verifier"])
        gh_user = oauth.get_user(tokens.access_token)
    except (OAuthError, UnauthorizedError) as exc:
        logger.warning("GitHub sign-in failed: %s", exc)
        return _back_to_login(settings, "github_rejected")

    user = auth_service.upsert_user(db, gh_user)
    auth_service.store_tokens(db, user, tokens, cipher)
    raw_session = auth_service.create_session(db, user, settings.session_ttl_days)
    db.commit()

    response = RedirectResponse(f"{settings.frontend_url}/", status_code=302)
    response.delete_cookie(OAUTH_COOKIE, path="/api/auth")
    response.set_cookie(
        settings.session_cookie_name,
        raw_session,
        max_age=settings.session_ttl_days * 24 * 3600,
        httponly=True,  # JavaScript cannot read it, so an XSS bug cannot steal it
        secure=settings.cookie_secure,
        samesite="lax",  # not sent on cross-site POSTs, which blocks CSRF on our POST routes
        path="/",
    )
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/logout", status_code=204)
def logout(request: Request, db: DbSession, settings: AppSettings) -> Response:
    auth_service.delete_session(db, request.cookies.get(settings.session_cookie_name))
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(settings.session_cookie_name, path="/")
    return response
