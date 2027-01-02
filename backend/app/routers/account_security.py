"""Settings for the optional sign-in protection: TOTP, recovery codes and passkeys."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from .. import challenges, passkeys, second_factor, totp
from ..config import get_settings
from ..crypto import SecretKeyMissing, encrypt
from ..deps import DB, CurrentUser
from ..i18n import http_error
from ..models import ChallengePurpose, Passkey, RecoveryCode, User
from ..protection import lock_user, remove_totp
from ..schemas import (
    CodeIn,
    PasskeyIn,
    PasskeyOut,
    PasswordConfirmIn,
    RecoveryCodesOut,
    SecurityOut,
    TotpSetupOut,
)
from ..security import verify_password
from ..sessions import end_other_sessions

router = APIRouter(prefix="/auth", tags=["auth"])


def _check_password(user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.wrong_password")


def _locked(db: DB, user: User) -> User:
    locked = lock_user(db, user.id)
    if locked is None:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "auth.not_signed_in")
    return locked


def _totp_available() -> bool:
    return len(get_settings().secret_key) >= 16  # the minimum app/crypto.py accepts


def _replace_recovery_codes(db: DB, user: User) -> RecoveryCodesOut:
    codes = totp.new_recovery_codes()
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    db.add_all(RecoveryCode(user_id=user.id, code_hash=totp.hash_recovery_code(c)) for c in codes)
    db.commit()
    return RecoveryCodesOut(recovery_codes=codes)


@router.get("/security", response_model=SecurityOut)
def security_status(db: DB, user: CurrentUser):
    left = db.scalar(select(func.count(RecoveryCode.id)).where(RecoveryCode.user_id == user.id))
    keys = db.scalars(select(Passkey).where(Passkey.user_id == user.id).order_by(Passkey.id)).all()
    return SecurityOut(
        totp_available=_totp_available(),
        totp_enabled=user.totp_enabled_at is not None,
        recovery_codes_left=left or 0,
        passkeys=[PasskeyOut.model_validate(k) for k in keys],
    )


@router.post("/totp/setup", response_model=TotpSetupOut)
def totp_setup(data: PasswordConfirmIn, db: DB, user: CurrentUser):
    """Creates a new secret. It only counts after `/totp/enable` has confirmed a code."""
    _check_password(user, data.password)
    user = _locked(db, user)
    if user.totp_enabled_at is not None:
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_already_enabled")
    secret = totp.new_secret()
    try:
        encrypted = encrypt(secret)
    except SecretKeyMissing as exc:
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_unavailable") from exc
    remove_totp(db, user)
    user.totp_secret_enc = encrypted
    db.commit()
    uri = totp.otpauth_uri(secret, user.username)
    return TotpSetupOut(secret=secret, uri=uri, qr_svg=totp.qr_data_uri(uri))


@router.post("/totp/enable", response_model=RecoveryCodesOut)
def totp_enable(data: CodeIn, db: DB, user: CurrentUser, budgie_session: Annotated[str | None, Cookie()] = None):
    user = _locked(db, user)
    if user.totp_enabled_at is not None:
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_already_enabled")
    if user.totp_secret_enc is None:
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_not_set_up")
    if not _totp_available():
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_unavailable")
    if not second_factor.use_totp_code(user, data.code):
        user.second_factor_failures += 1
        if user.second_factor_failures >= second_factor.MAX_FAILURES:
            remove_totp(db, user)  # a new setup needs the password again
        db.commit()
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.wrong_code")
    user.second_factor_failures = 0
    user.totp_enabled_at = func.now()
    end_other_sessions(db, user.id, budgie_session or "")
    return _replace_recovery_codes(db, user)


@router.post("/totp/disable", status_code=204)
def totp_disable(data: PasswordConfirmIn, db: DB, user: CurrentUser):
    _check_password(user, data.password)
    remove_totp(db, _locked(db, user))
    db.commit()


@router.post("/recovery-codes", response_model=RecoveryCodesOut)
def new_recovery_codes(data: PasswordConfirmIn, db: DB, user: CurrentUser):
    _check_password(user, data.password)
    user = _locked(db, user)
    if user.totp_enabled_at is None:
        raise http_error(status.HTTP_409_CONFLICT, "auth.totp_not_enabled")
    return _replace_recovery_codes(db, user)


@router.post("/passkeys/options")
def passkey_options(data: PasswordConfirmIn, request: Request, response: Response, db: DB, user: CurrentUser):
    _check_password(user, data.password)
    rp = passkeys.relying_party(request)
    user = _locked(db, user)
    options, challenge = passkeys.registration_options(db, user, rp)
    challenges.create(db, response, ChallengePurpose.passkey_register, user.id, challenge)
    return options


@router.post("/passkeys", response_model=PasskeyOut, status_code=201)
def add_passkey(
    data: PasskeyIn,
    request: Request,
    response: Response,
    db: DB,
    user: CurrentUser,
    budgie_challenge: Annotated[str | None, Cookie()] = None,
):
    challenge = challenges.consume(db, budgie_challenge, ChallengePurpose.passkey_register, user.id)
    if challenge is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.passkey_register_failed")
    passkey = passkeys.verify_registration(data.credential, challenge, passkeys.relying_party(request), user, data.name)
    db.add(passkey)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise http_error(status.HTTP_409_CONFLICT, "auth.passkey_exists") from exc
    challenges.clear_cookie(response)
    return passkey


@router.delete("/passkeys/{passkey_id}", status_code=204)
def delete_passkey(passkey_id: int, db: DB, user: CurrentUser):
    passkey = db.get(Passkey, passkey_id)
    if passkey is None or passkey.user_id != user.id:
        raise http_error(status.HTTP_404_NOT_FOUND, "auth.passkey_not_found")
    db.delete(passkey)
    db.commit()
