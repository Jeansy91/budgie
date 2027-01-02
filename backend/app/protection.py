"""The optional sign-in protection of a user: TOTP, recovery codes and passkeys."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import AuthChallenge, Passkey, RecoveryCode, User, UserSession


def lock_user(db: Session, user_id: int) -> User | None:
    """Loads the user and locks the row until the transaction ends.

    Serializes everything that reads and changes the protection of a user, e.g. parallel code guesses.
    """
    return db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))


def remove_totp(db: Session, user: User) -> None:
    """Turns TOTP off: secret, recovery codes and counters. Does not commit."""
    user.totp_secret_enc = None
    user.totp_enabled_at = None
    user.totp_last_step = None
    user.second_factor_failures = 0
    user.second_factor_locked_until = None
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))


def remove_protection(db: Session, user: User) -> None:
    """Removes TOTP and passkeys and signs the user out everywhere. Does not commit.

    For someone who lost their device. Used by the admin reset and, for the only admin, from the
    command line inside the api container.
    """
    lock_user(db, user.id)
    remove_totp(db, user)
    db.execute(delete(Passkey).where(Passkey.user_id == user.id))
    db.execute(delete(AuthChallenge).where(AuthChallenge.user_id == user.id))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
