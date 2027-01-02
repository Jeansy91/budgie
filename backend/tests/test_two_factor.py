"""TOTP, recovery codes, the lock after wrong codes and the admin reset."""

import base64
import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import totp
from app.config import get_settings
from app.db import SessionLocal
from app.main import app
from app.models import AuthChallenge, Household, Passkey, RecoveryCode, User, UserSession
from app.protection import remove_protection
from app.security import hash_password

from .soft_authenticator import Authenticator

EN = {"Accept-Language": "en"}
PASSWORD = "geheim123"


@pytest.fixture
def clock(monkeypatch):
    """A clock for app.totp that only moves when told to."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(totp, "time", SimpleNamespace(time=lambda: now[0]))

    class Clock:
        def code(self, secret: str, offset: int = 0) -> str:
            return totp.code_at(base64.b32decode(secret), totp.current_step() + offset)

        def tick(self) -> None:
            now[0] += totp.PERIOD

    return Clock()


def login(username="alex", password=PASSWORD):
    client = TestClient(app)
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return client, r


def second_factor(client, code):
    return client.post("/api/auth/login/second-factor", json={"code": code}, headers=EN)


def enable_totp(client, clock):
    r = client.post("/api/auth/totp/setup", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    r = client.post("/api/auth/totp/enable", json={"code": clock.code(secret)})
    assert r.status_code == 200, r.text
    clock.tick()
    return secret, r.json()["recovery_codes"]


def db_user(username="alex") -> User:
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.username == username))


def count(model, username="alex") -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model).where(model.user_id == db_user(username).id))


def wrong_code(clock, secret) -> str:
    valid = {clock.code(secret, offset) for offset in (-1, 0, 1)}
    return next(c for c in ("000000", "111111", "222222", "333333") if c not in valid)


def add_passkey(client, authenticator=None) -> tuple[Authenticator, int]:
    authenticator = authenticator or Authenticator()
    options = client.post("/api/auth/passkeys/options", json={"password": PASSWORD}).json()
    r = client.post("/api/auth/passkeys", json={"name": "Phone", "credential": authenticator.create(options)})
    assert r.status_code == 201, r.text
    return authenticator, r.json()["id"]


def add_user(admin, username="kim", is_admin=False) -> int:
    body = {"username": username, "display_name": username, "password": PASSWORD, "is_admin": is_admin}
    r = admin.post("/api/users", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["protected"] is False
    return r.json()["id"]


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (59, "94287082"),
        (1111111109, "07081804"),
        (1111111111, "14050471"),
        (1234567890, "89005924"),
        (2000000000, "69279037"),
        (20000000000, "65353130"),
    ],
)
def test_rfc6238_vectors(moment, expected):
    assert totp.code_at(b"12345678901234567890", totp.current_step(moment), digits=8) == expected
    assert totp.code_at(b"12345678901234567890", totp.current_step(moment)) == expected[-6:]


def test_totp_window_and_used_steps():
    secret = base64.b32encode(b"12345678901234567890").decode()
    key = b"12345678901234567890"
    for offset in (-1, 0, 1):
        assert totp.matching_step(secret, totp.code_at(key, 1000 + offset), None, now=30000) == 1000 + offset
    for offset in (-2, 2):
        assert totp.matching_step(secret, totp.code_at(key, 1000 + offset), None, now=30000) is None
    assert totp.matching_step(secret, totp.code_at(key, 1000), 1000, now=30000) is None


def test_recovery_code_format():
    codes = totp.new_recovery_codes()
    assert len(set(codes)) == 10
    assert len(set(totp.RECOVERY_ALPHABET)) == 32
    assert all(re.fullmatch(r"([a-km-np-z2-9]{4}-){2}[a-km-np-z2-9]{4}", c) for c in codes)
    assert totp.hash_recovery_code(" ABCD efgh-JKMN ") == totp.hash_recovery_code("abcdefghjkmn")


def test_full_flow(admin, clock):
    status = admin.get("/api/auth/security").json()
    assert status == {"totp_available": True, "totp_enabled": False, "recovery_codes_left": 0, "passkeys": []}

    setup = admin.post("/api/auth/totp/setup", json={"password": PASSWORD}).json()
    uri = urlsplit(setup["uri"])
    assert (uri.scheme, uri.netloc, unquote(uri.path)) == ("otpauth", "totp", "/Budgie:alex")
    assert parse_qs(uri.query) == {"secret": [setup["secret"]], "issuer": ["Budgie"]}
    assert setup["qr_svg"].startswith("data:image/svg+xml")
    user = db_user()
    assert user.totp_enabled_at is None and setup["secret"] not in user.totp_secret_enc

    # A setup that is not confirmed does not ask for a second factor
    assert login()[1].json()["second_factor_required"] is False
    assert admin.get("/api/users").json()[0]["protected"] is False

    r = admin.post("/api/auth/totp/enable", json={"code": wrong_code(clock, setup["secret"])}, headers=EN)
    assert (r.status_code, r.json()["detail"]) == (400, "Wrong code")
    used = clock.code(setup["secret"])
    codes = admin.post("/api/auth/totp/enable", json={"code": used}).json()["recovery_codes"]
    assert len(codes) == 10
    assert admin.get("/api/auth/security").json()["recovery_codes_left"] == 10
    assert admin.get("/api/users").json()[0]["protected"] is True
    assert "protected" not in admin.get("/api/auth/me").json()
    assert admin.post("/api/auth/totp/setup", json={"password": PASSWORD}).status_code == 409
    assert admin.post("/api/auth/totp/enable", json={"code": used}).status_code == 409

    client, r = login()
    assert r.json() == {"second_factor_required": True, "me": None}
    assert "budgie_session" not in client.cookies
    assert client.get("/api/auth/me").status_code == 401
    cookie = r.headers["set-cookie"].lower()
    for part in ("budgie_challenge=", "httponly", "samesite=strict", "path=/api/auth", "max-age=300"):
        assert part in cookie

    # The code that confirmed the setup is used up
    assert second_factor(client, used).status_code == 401
    clock.tick()
    good = clock.code(setup["secret"])
    r = second_factor(client, f"{good[:3]} {good[3:]}")
    assert r.status_code == 200 and r.json()["username"] == "alex"
    assert client.get("/api/auth/me").status_code == 200
    assert "budgie_challenge" not in client.cookies

    # Replayed in a new sign-in
    other, _ = login()
    assert second_factor(other, good).status_code == 401
    assert "budgie_session" not in other.cookies

    assert admin.post("/api/auth/totp/disable", json={"password": PASSWORD}).status_code == 204
    user = db_user()
    assert user.totp_secret_enc is None and user.totp_last_step is None and user.second_factor_failures == 0
    assert count(RecoveryCode) == 0
    assert login()[1].json()["second_factor_required"] is False
    # The sign-in that was waiting for a code is over
    r = second_factor(other, codes[0])
    assert (r.status_code, r.json()["detail"]["code"]) == (401, "login_expired")


def test_login_expired(admin, clock):
    secret, _ = enable_totp(admin, clock)
    r = second_factor(TestClient(app), "123456")
    assert (r.status_code, r.json()["detail"]["code"]) == (401, "login_expired")

    client, _ = login()
    with SessionLocal() as db:
        db.scalar(select(AuthChallenge)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    r = second_factor(client, clock.code(secret))
    assert r.json()["detail"]["code"] == "login_expired"
    assert db_user().second_factor_failures == 0

    # A new challenge purges expired ones, and a challenge works only once
    client, _ = login()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AuthChallenge)) == 1
    token = client.cookies["budgie_challenge"]
    assert second_factor(client, clock.code(secret)).status_code == 200
    clock.tick()
    again = TestClient(app)
    again.cookies.set("budgie_challenge", token)
    assert second_factor(again, clock.code(secret)).json()["detail"]["code"] == "login_expired"


def assert_only_current_session_left(current, other, waiting):
    assert current.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert count(UserSession) == 1 and count(AuthChallenge) == 0
    if waiting is not None:
        assert second_factor(waiting, "123456").json()["detail"]["code"] == "login_expired"


def test_password_change_ends_other_sessions(admin, clock):
    secret, _ = enable_totp(admin, clock)
    other, _ = login()
    assert second_factor(other, clock.code(secret)).status_code == 200
    waiting, _ = login()
    admin.post("/api/auth/passkeys/options", json={"password": PASSWORD})
    assert count(AuthChallenge) == 2

    body = {"current_password": "falsch", "new_password": "neues-passwort"}
    assert admin.post("/api/auth/password", json=body).status_code == 400
    assert count(UserSession) == 2
    body["current_password"] = PASSWORD
    assert admin.post("/api/auth/password", json=body).status_code == 204
    assert_only_current_session_left(admin, other, waiting)


def test_enabling_totp_ends_other_sessions(admin, clock):
    other, _ = login()
    add_user(admin)
    kim, _ = login("kim")
    secret = admin.post("/api/auth/totp/setup", json={"password": PASSWORD}).json()["secret"]
    admin.post("/api/auth/passkeys/options", json={"password": PASSWORD})
    assert admin.post("/api/auth/totp/enable", json={"code": "nope"}).status_code == 400
    assert other.get("/api/auth/me").status_code == 200

    assert admin.post("/api/auth/totp/enable", json={"code": clock.code(secret)}).status_code == 200
    assert_only_current_session_left(admin, other, None)
    assert kim.get("/api/auth/me").status_code == 200


def test_wrong_codes_while_enabling_discard_the_setup(admin, clock):
    def enable(code):
        return admin.post("/api/auth/totp/enable", json={"code": code}, headers=EN)

    def setup():
        return admin.post("/api/auth/totp/setup", json={"password": PASSWORD}).json()["secret"]

    secret = setup()
    for _ in range(4):
        assert enable(wrong_code(clock, secret)).status_code == 400
    assert db_user().second_factor_failures == 4
    secret = setup()  # a new setup starts counting again
    assert db_user().second_factor_failures == 0

    for _ in range(5):
        assert enable(wrong_code(clock, secret)).status_code == 400
    user = db_user()
    assert user.totp_secret_enc is None and user.second_factor_failures == 0
    assert user.second_factor_locked_until is None
    r = enable(clock.code(secret))
    assert (r.status_code, r.json()["detail"]) == (409, "Please start the setup again")
    assert admin.get("/api/auth/me").status_code == 200

    secret = setup()
    assert enable(wrong_code(clock, secret)).status_code == 400
    assert enable(clock.code(secret)).status_code == 200
    assert db_user().second_factor_failures == 0


def test_lock_after_wrong_codes(admin, clock):
    secret, codes = enable_totp(admin, clock)
    client, _ = login()
    wrong = wrong_code(clock, secret)
    for _ in range(4):
        assert second_factor(client, wrong).status_code == 401
    assert db_user().second_factor_failures == 4
    assert second_factor(client, "not-a-code").status_code == 401
    assert db_user().second_factor_locked_until > datetime.now(UTC) + timedelta(minutes=14)

    # Right codes are refused too, also after a new password login
    for c in (client, login()[0]):
        r = second_factor(c, clock.code(secret))
        assert r.status_code == 429 and "15 minutes" in r.json()["detail"]
        assert second_factor(c, codes[0]).status_code == 429
    assert count(RecoveryCode) == 10

    with SessionLocal() as db:
        db.get(User, db_user().id).second_factor_locked_until = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert second_factor(client, wrong).status_code == 401  # counting starts again
    assert db_user().second_factor_failures == 1
    assert second_factor(client, clock.code(secret)).status_code == 200
    user = db_user()
    assert user.second_factor_failures == 0 and user.second_factor_locked_until is None


def test_recovery_codes(admin, clock):
    _, codes = enable_totp(admin, clock)
    client, _ = login()
    assert second_factor(client, f"  {codes[0].upper().replace('-', ' ')} ").status_code == 200
    assert admin.get("/api/auth/security").json()["recovery_codes_left"] == 9
    assert second_factor(login()[0], codes[0]).status_code == 401

    fresh, _ = login("alex")
    assert second_factor(fresh, codes[1].replace("-", "")).status_code == 200
    r = fresh.post("/api/auth/recovery-codes", json={"password": PASSWORD})
    new = r.json()["recovery_codes"]
    assert len(new) == 10 and not set(new) & set(codes)
    assert second_factor(login()[0], codes[2]).status_code == 401
    assert second_factor(login()[0], new[0]).status_code == 200


@pytest.mark.parametrize("key", ["ein-anderer-schluessel-123", ""])
def test_recovery_code_after_key_change(admin, clock, monkeypatch, key):
    secret, codes = enable_totp(admin, clock)
    monkeypatch.setattr(get_settings(), "secret_key", key)
    client, _ = login()
    assert second_factor(client, clock.code(secret)).status_code == 401
    assert second_factor(client, codes[0]).status_code == 200


def test_missing_secret_key(admin, clock, monkeypatch):
    secret = admin.post("/api/auth/totp/setup", json={"password": PASSWORD}).json()["secret"]
    monkeypatch.setattr(get_settings(), "secret_key", "")
    r = admin.post("/api/auth/totp/enable", json={"code": clock.code(secret)}, headers=EN)
    assert r.status_code == 409
    assert admin.get("/api/auth/security").json()["totp_available"] is False
    r = admin.post("/api/auth/totp/setup", json={"password": PASSWORD}, headers=EN)
    assert r.status_code == 409 and "BUDGIE_SECRET_KEY" in r.json()["detail"]


def test_password_required(admin, clock):
    enable_totp(admin, clock)
    for path in ("totp/setup", "totp/disable", "recovery-codes", "passkeys/options"):
        r = admin.post(f"/api/auth/{path}", json={"password": "falsch"}, headers=EN)
        assert (r.status_code, r.json()["detail"]) == (400, "Current password is wrong"), path
        assert admin.post(f"/api/auth/{path}", json={}).status_code == 422
    assert admin.get("/api/auth/security").json()["totp_enabled"] is True


def test_totp_steps_need_setup_or_activation(admin):
    assert admin.post("/api/auth/totp/enable", json={"code": "123456"}).status_code == 409
    assert admin.post("/api/auth/recovery-codes", json={"password": PASSWORD}).status_code == 409


def test_security_needs_a_session(client):
    assert client.get("/api/auth/security").status_code == 401
    assert client.post("/api/auth/totp/setup", json={"password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/passkeys/options", json={"password": PASSWORD}).status_code == 401


def test_admin_reset(admin, clock):
    kim_id = add_user(admin)
    kim, _ = login("kim")
    enable_totp(kim, clock)
    add_passkey(kim)
    waiting, _ = login("kim")
    assert [u["protected"] for u in admin.get("/api/users").json()] == [False, True]

    r = admin.delete(f"/api/users/{kim_id}/protection")
    assert r.status_code == 204
    assert kim.get("/api/auth/me").status_code == 401
    assert second_factor(waiting, "123456").json()["detail"]["code"] == "login_expired"
    user = db_user("kim")
    assert user.totp_secret_enc is None and user.totp_enabled_at is None
    assert [count(m, "kim") for m in (RecoveryCode, Passkey, UserSession, AuthChallenge)] == [0, 0, 0, 0]
    assert login("kim")[1].json()["second_factor_required"] is False
    assert admin.get("/api/auth/me").status_code == 200


def test_remove_protection_from_the_command_line(admin, clock):
    enable_totp(admin, clock)
    add_passkey(admin)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "alex"))
        remove_protection(db, user)
        # Nothing happens before the commit
        assert count(Passkey) == 1
        db.commit()
    assert [count(m) for m in (RecoveryCode, Passkey, UserSession)] == [0, 0, 0]
    assert db_user().totp_enabled_at is None
    assert login()[1].json()["second_factor_required"] is False


def test_admin_reset_refused(admin):
    kim_id = add_user(admin)
    add_user(admin, "sam")
    admin_id = admin.get("/api/auth/me").json()["id"]
    with SessionLocal() as db:
        household = Household(name="Andere")
        db.add(household)
        db.flush()
        stranger = User(
            household_id=household.id, username="other", display_name="O", password_hash=hash_password(PASSWORD)
        )
        db.add(stranger)
        db.commit()
    kim, _ = login("kim")
    sam, _ = login("sam")
    add_passkey(kim)

    r = sam.delete(f"/api/users/{kim_id}/protection")
    assert r.status_code == 403
    r = TestClient(app).delete(f"/api/users/{kim_id}/protection")
    assert r.status_code == 401
    r = admin.delete(f"/api/users/{admin_id}/protection")
    assert r.status_code == 400
    r = admin.delete(f"/api/users/{stranger.id}/protection")
    assert r.status_code == 404
    r = admin.delete("/api/users/99999/protection")
    assert r.status_code == 404
    assert count(Passkey, "kim") == 1 and kim.get("/api/auth/me").status_code == 200
