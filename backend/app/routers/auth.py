from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status
from sqlalchemy import delete, exists, func, select

from .. import challenges, passkeys, second_factor
from ..deps import DB, SESSION_COOKIE, CurrentUser
from ..i18n import http_error, t
from ..models import ChallengePurpose, Household, Passkey, User, UserSession
from ..protection import lock_user
from ..schemas import (
    CodeIn,
    CredentialIn,
    LoginIn,
    LoginOut,
    MeOut,
    MePatch,
    PasswordIn,
    SetupIn,
    SetupStatus,
)
from ..security import hash_password, verify_password
from ..seed import seed_categories
from ..sessions import end_other_sessions, me_out, start_session

router = APIRouter(prefix="/auth", tags=["auth"])

# Checked for unknown usernames so the response time stays the same
_DUMMY_HASH = hash_password("budgie-dummy-password")


@router.get("/setup", response_model=SetupStatus)
def setup_status(db: DB):
    return SetupStatus(
        needs_setup=db.scalar(select(func.count(User.id))) == 0,
        passkey_login=bool(db.scalar(select(exists().select_from(Passkey)))),
    )


@router.post("/setup", response_model=MeOut, status_code=201)
def setup(data: SetupIn, db: DB, response: Response):
    """Initial setup: creates the household, the first user (admin) and the default categories."""
    # The lock prevents two concurrent calls from creating two households
    db.execute(select(func.pg_advisory_xact_lock(4711)))
    if (db.scalar(select(func.count(User.id))) or 0) > 0:
        raise http_error(status.HTTP_409_CONFLICT, "auth.already_set_up")
    household = Household(name=data.household_name)
    db.add(household)
    db.flush()
    seed_categories(db, household.id)
    user = User(
        household_id=household.id,
        username=data.username.lower(),
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        is_admin=True,
    )
    db.add(user)
    db.commit()
    start_session(db, response, user)
    return me_out(user)


@router.post("/login", response_model=LoginOut)
def login(data: LoginIn, db: DB, response: Response):
    user = db.scalar(select(User).where(User.username == data.username.strip().lower()))
    if user is None:
        verify_password(data.password, _DUMMY_HASH)
        raise http_error(status.HTTP_401_UNAUTHORIZED, "auth.invalid_login")
    if not verify_password(data.password, user.password_hash):
        raise http_error(status.HTTP_401_UNAUTHORIZED, "auth.invalid_login")
    if user.totp_enabled_at is not None:
        challenges.create(db, response, ChallengePurpose.login_second_factor, user.id)
        return LoginOut(second_factor_required=True, me=None)
    start_session(db, response, user)
    return LoginOut(second_factor_required=False, me=me_out(user))


def _login_expired() -> HTTPException:
    # The code tells the UI to go back to the password step
    detail = {"code": "login_expired", "message": t("auth.login_expired")}
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail)


@router.post("/login/second-factor", response_model=MeOut)
def login_second_factor(
    data: CodeIn, db: DB, response: Response, budgie_challenge: Annotated[str | None, Cookie()] = None
):
    purpose = ChallengePurpose.login_second_factor
    user_id = challenges.find_user_id(db, budgie_challenge, purpose)
    if budgie_challenge is None or user_id is None:
        raise _login_expired()
    user = lock_user(db, user_id)
    # Looked up again under the lock: a parallel request may have used the challenge
    if user is None or user.totp_enabled_at is None or challenges.find_user_id(db, budgie_challenge, purpose) is None:
        raise _login_expired()
    if second_factor.is_locked(user):
        raise http_error(status.HTTP_429_TOO_MANY_REQUESTS, "auth.second_factor_locked")
    if not second_factor.check_code(db, user, data.code):
        db.commit()  # keep the count of wrong codes
        raise http_error(status.HTTP_401_UNAUTHORIZED, "auth.wrong_code")
    challenges.discard(db, budgie_challenge)
    challenges.clear_cookie(response)
    start_session(db, response, user)
    return me_out(user)


@router.post("/passkey/login/options")
def passkey_login_options(request: Request, db: DB, response: Response):
    options, challenge = passkeys.login_options(passkeys.relying_party(request))
    challenges.create(db, response, ChallengePurpose.passkey_login, challenge=challenge)
    return options


@router.post("/passkey/login", response_model=MeOut)
def passkey_login(
    data: CredentialIn,
    request: Request,
    db: DB,
    response: Response,
    budgie_challenge: Annotated[str | None, Cookie()] = None,
):
    """A passkey signs in on its own: it already proves possession and user verification."""
    challenge = challenges.consume(db, budgie_challenge, ChallengePurpose.passkey_login)
    user = None
    if challenge is not None:
        user = passkeys.authenticate(db, data.credential, challenge, passkeys.relying_party(request))
    if user is None:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "auth.passkey_failed")
    challenges.clear_cookie(response)
    start_session(db, response, user)
    return me_out(user)


@router.post("/logout", status_code=204)
def logout(db: DB, response: Response, user: CurrentUser):
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser):
    return me_out(user)


@router.patch("/me", response_model=MeOut)
def update_me(data: MePatch, db: DB, user: CurrentUser):
    """Personal preferences. `language: null` follows the browser language."""
    user.language = data.language
    db.commit()
    return me_out(user)


@router.post("/password", status_code=204)
def change_password(
    data: PasswordIn, db: DB, user: CurrentUser, budgie_session: Annotated[str | None, Cookie()] = None
):
    if not verify_password(data.current_password, user.password_hash):
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.wrong_password")
    user.password_hash = hash_password(data.new_password)
    end_other_sessions(db, user.id, budgie_session or "")
    db.commit()
