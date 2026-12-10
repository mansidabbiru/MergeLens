"""Sign-in bookkeeping: users, encrypted GitHub tokens, and login sessions."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import UnauthorizedError
from app.models import GithubToken, User, UserSession
from app.services.crypto import TokenCipher
from app.services.github_oauth import GitHubOAuthClient, GitHubUser, OAuthError, TokenSet

# Refresh a little before the real expiry, so a token never dies in the middle of a request.
REFRESH_MARGIN = timedelta(minutes=5)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def upsert_user(db: Session, gh_user: GitHubUser) -> User:
    """Create the user on first sign-in; refresh login, name and avatar on later ones."""
    user = db.scalar(select(User).where(User.github_id == gh_user.id))
    if user is None:
        user = User(github_id=gh_user.id, login=gh_user.login)
        db.add(user)
    user.login = gh_user.login
    user.name = gh_user.name
    user.avatar_url = gh_user.avatar_url
    db.flush()
    return user


def store_tokens(db: Session, user: User, tokens: TokenSet, cipher: TokenCipher) -> None:
    row = db.scalar(select(GithubToken).where(GithubToken.user_id == user.id))
    if row is None:
        row = GithubToken(user_id=user.id, access_token_encrypted="")
        db.add(row)
    row.access_token_encrypted = cipher.encrypt(tokens.access_token)
    row.access_token_expires_at = tokens.access_token_expires_at
    row.refresh_token_encrypted = (
        cipher.encrypt(tokens.refresh_token) if tokens.refresh_token else None
    )
    row.refresh_token_expires_at = tokens.refresh_token_expires_at
    db.flush()


def create_session(db: Session, user: User, ttl_days: int) -> str:
    """Return the raw token for the cookie. Only its hash is stored."""
    raw_token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_session_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(days=ttl_days),
        )
    )
    db.flush()
    return raw_token


def user_for_session(db: Session, raw_token: str | None) -> User | None:
    if not raw_token:
        return None
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(raw_token))
    )
    now = datetime.now(UTC)
    if session is None or session.expires_at <= now:
        return None
    session.last_seen_at = now
    return db.get(User, session.user_id)


def delete_session(db: Session, raw_token: str | None) -> None:
    if raw_token:
        db.execute(
            delete(UserSession).where(UserSession.token_hash == hash_session_token(raw_token))
        )


def sign_out_everywhere(db: Session, user_id: int) -> None:
    """Used when GitHub access is gone: drop the tokens and every session of this user."""
    db.execute(delete(GithubToken).where(GithubToken.user_id == user_id))
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))


def get_access_token(db: Session, user: User, oauth: GitHubOAuthClient, cipher: TokenCipher) -> str:
    """A GitHub access token for this user, refreshed first if it is about to expire.

    Raises UnauthorizedError when the user must sign in again (token revoked or refresh
    token expired). Every GitHub call from Day 4 on starts here.
    """
    row = db.scalar(select(GithubToken).where(GithubToken.user_id == user.id))
    if row is None:
        raise UnauthorizedError("Please sign in with GitHub again.")

    expires_at = row.access_token_expires_at
    if expires_at is None or expires_at - REFRESH_MARGIN > datetime.now(UTC):
        return cipher.decrypt(row.access_token_encrypted)

    if row.refresh_token_encrypted is None:
        sign_out_everywhere(db, user.id)
        db.commit()
        raise UnauthorizedError("Your GitHub session expired. Please sign in again.")
    try:
        tokens = oauth.refresh(cipher.decrypt(row.refresh_token_encrypted))
    except OAuthError as exc:
        sign_out_everywhere(db, user.id)
        db.commit()
        raise UnauthorizedError("Your GitHub session expired. Please sign in again.") from exc

    store_tokens(db, user, tokens, cipher)
    db.commit()
    return tokens.access_token
