"""Checking the second factor after the password, with a lock after repeated wrong codes."""

import hmac
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import totp
from .crypto import SecretKeyMissing, decrypt
from .models import RecoveryCode, User

MAX_FAILURES = 5
LOCK_TIME = timedelta(minutes=15)


def is_locked(user: User) -> bool:
    return user.second_factor_locked_until is not None and user.second_factor_locked_until > datetime.now(UTC)


def use_totp_code(user: User, code: str) -> bool:
    """Checks a 6-digit code and marks its time step as used. The user row must be locked."""
    code = "".join(code.split())
    if not re.fullmatch(r"[0-9]{6}", code) or user.totp_secret_enc is None:
        return False
    try:
        secret = decrypt(user.totp_secret_enc).decode()
    except (SecretKeyMissing, ValueError):  # key removed or changed: recovery codes still work
        return False
    step = totp.matching_step(secret, code, user.totp_last_step)
    if step is None:
        return False
    user.totp_last_step = step
    return True


def _use_recovery_code(db: Session, user: User, code: str) -> bool:
    wanted = totp.hash_recovery_code(code)
    rows = db.execute(select(RecoveryCode.id, RecoveryCode.code_hash).where(RecoveryCode.user_id == user.id))
    match = None
    for code_id, code_hash in rows:
        if hmac.compare_digest(code_hash, wanted):
            match = code_id
    if match is None:
        return False
    return db.scalar(delete(RecoveryCode).where(RecoveryCode.id == match).returning(RecoveryCode.id)) is not None


def check_code(db: Session, user: User, code: str) -> bool:
    """Checks a TOTP or recovery code and counts wrong ones. The user row must be locked; does not commit."""
    if use_totp_code(user, code) or _use_recovery_code(db, user, code):
        user.second_factor_failures = 0
        user.second_factor_locked_until = None
        return True
    user.second_factor_failures += 1
    if user.second_factor_failures >= MAX_FAILURES:
        user.second_factor_failures = 0
        user.second_factor_locked_until = datetime.now(UTC) + LOCK_TIME
    return False
