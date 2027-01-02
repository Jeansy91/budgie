"""Login sessions, shared by every way of signing in."""

from datetime import UTC, datetime, timedelta

from fastapi import Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .config import get_settings
from .deps import SESSION_COOKIE
from .models import AuthChallenge, User, UserSession
from .schemas import MeOut
from .security import hash_token, new_session_token


def start_session(db: Session, response: Response, user: User) -> None:
    """Creates a session and sets its cookie. Commits."""
    settings = get_settings()
    token = new_session_token()
    expires = datetime.now(UTC) + timedelta(days=settings.session_days)
    db.execute(delete(UserSession).where(UserSession.expires_at < datetime.now(UTC)))
    db.add(UserSession(token_hash=hash_token(token), user_id=user.id, expires_at=expires))
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
    )


def end_other_sessions(db: Session, user_id: int, current_token: str) -> None:
    """After the sign-in data changed: ends every other session and every pending challenge. Does not commit."""
    db.execute(
        delete(UserSession).where(UserSession.user_id == user_id, UserSession.token_hash != hash_token(current_token))
    )
    db.execute(delete(AuthChallenge).where(AuthChallenge.user_id == user_id))


def me_out(user: User) -> MeOut:
    return MeOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        is_admin=user.is_admin,
        household_name=user.household.name,
        language=user.language,
    )
