"""Short-lived state between the two steps of a sign-in or passkey registration.

The browser holds a random token in a cookie, the database only its hash.
"""

from datetime import UTC, datetime, timedelta

from fastapi import Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AuthChallenge, ChallengePurpose
from .security import hash_token, new_session_token

CHALLENGE_COOKIE = "budgie_challenge"
_COOKIE_PATH = "/api/auth"
_LIFETIME = timedelta(minutes=5)


def create(
    db: Session,
    response: Response,
    purpose: ChallengePurpose,
    user_id: int | None = None,
    challenge: bytes | None = None,
) -> None:
    """Stores a challenge and sets its cookie. Commits."""
    token = new_session_token()
    now = datetime.now(UTC)
    db.execute(delete(AuthChallenge).where(AuthChallenge.expires_at <= now))
    db.add(
        AuthChallenge(
            token_hash=hash_token(token),
            user_id=user_id,
            purpose=purpose,
            challenge=challenge,
            expires_at=now + _LIFETIME,
        )
    )
    db.commit()
    response.set_cookie(
        CHALLENGE_COOKIE,
        token,
        max_age=int(_LIFETIME.total_seconds()),
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="strict",
        path=_COOKIE_PATH,
    )


def clear_cookie(response: Response) -> None:
    response.delete_cookie(CHALLENGE_COOKIE, path=_COOKIE_PATH)


def _valid(token: str, purpose: ChallengePurpose):
    return (
        AuthChallenge.token_hash == hash_token(token),
        AuthChallenge.purpose == purpose,
        AuthChallenge.expires_at > datetime.now(UTC),
    )


def find_user_id(db: Session, token: str | None, purpose: ChallengePurpose) -> int | None:
    """User of a valid challenge, without using it up."""
    if not token:
        return None
    return db.scalar(select(AuthChallenge.user_id).where(*_valid(token, purpose)))


def discard(db: Session, token: str) -> None:
    """Deletes a challenge. Does not commit."""
    db.execute(delete(AuthChallenge).where(AuthChallenge.token_hash == hash_token(token)))


def consume(db: Session, token: str | None, purpose: ChallengePurpose, user_id: int | None = None) -> bytes | None:
    """Takes the WebAuthn challenge out of the database. Commits.

    Deleting and reading is one statement, so a challenge works only once, whether or not the
    verification that follows succeeds.
    """
    if not token:
        return None
    query = delete(AuthChallenge).where(*_valid(token, purpose))
    if user_id is not None:
        query = query.where(AuthChallenge.user_id == user_id)
    challenge = db.scalar(query.returning(AuthChallenge.challenge))
    db.commit()
    return challenge
