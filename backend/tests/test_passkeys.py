"""Adding passkeys and signing in with them, with a software authenticator."""

import base64
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import totp
from app.config import get_settings
from app.db import SessionLocal
from app.main import app
from app.models import AuthChallenge, Passkey

from .soft_authenticator import Authenticator, b64, unb64
from .test_two_factor import PASSWORD, add_passkey, add_user, enable_totp, login


class _RealClock:
    """TOTP codes for the current time, for tests that only need TOTP to be on."""

    def code(self, secret):
        return totp.code_at(base64.b32decode(secret), totp.current_step())

    def tick(self):
        pass


@pytest.fixture(autouse=True)
def no_configured_origin(monkeypatch):
    monkeypatch.setattr(get_settings(), "origin", "")


def login_options(client):
    r = client.post("/api/auth/passkey/login/options")
    assert r.status_code == 200, r.text
    return r.json()


def sign_in(client, credential):
    return client.post("/api/auth/passkey/login", json={"credential": credential})


def register_options(client):
    r = client.post("/api/auth/passkeys/options", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()


def register(client, credential, name="Phone"):
    return client.post("/api/auth/passkeys", json={"name": name, "credential": credential})


def test_registration(admin):
    assert admin.get("/api/auth/setup").json()["passkey_login"] is False
    options = register_options(admin)
    assert options["rp"] == {"name": "Budgie", "id": "testserver"}
    assert options["user"]["name"] == "alex" and len(unb64(options["user"]["id"])) == 32
    assert options["authenticatorSelection"]["residentKey"] == "required"
    assert options["authenticatorSelection"]["userVerification"] == "required"
    assert options["attestation"] == "none" and options["excludeCredentials"] == []

    device = Authenticator()
    r = register(admin, device.create(options), "  My phone ")
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "My phone" and r.json()["last_used_at"] is None
    assert admin.get("/api/auth/setup").json()["passkey_login"] is True
    assert admin.get("/api/auth/security").json()["passkeys"] == [r.json()]
    assert admin.get("/api/users").json()[0]["protected"] is True

    again = register_options(admin)
    assert again["user"]["id"] == options["user"]["id"]
    assert [c["id"] for c in again["excludeCredentials"]] == [b64(device.credential_id)]
    assert again["excludeCredentials"][0]["transports"] == ["internal", "hybrid"]
    assert register(admin, device.create(again)).status_code == 409


def test_sign_in(admin):
    device, _ = add_passkey(admin)
    client = TestClient(app)
    options = login_options(client)
    assert options["userVerification"] == "required" and options["allowCredentials"] == []
    assert options["rpId"] == "testserver"
    r = sign_in(client, device.get(options))
    assert r.status_code == 200 and r.json()["username"] == "alex"
    assert client.get("/api/auth/me").status_code == 200
    with SessionLocal() as db:
        passkey = db.scalar(select(Passkey))
        assert passkey.sign_count == 1 and passkey.last_used_at is not None


def test_sign_in_skips_totp(admin):
    enable_totp(admin, _RealClock())
    device, _ = add_passkey(admin)
    client = TestClient(app)
    assert sign_in(client, device.get(login_options(client))).status_code == 200
    assert client.get("/api/auth/me").status_code == 200


@pytest.mark.parametrize(
    "wrong",
    [
        {"origin": "https://evil.example"},
        {"origin": "http://testserver"},
        {"rp_id": "evil.example"},
        {"verified": False},
        {"tamper": True},
    ],
)
def test_sign_in_refused(admin, wrong):
    device, _ = add_passkey(admin)
    client = TestClient(app)
    options = login_options(client)
    assert sign_in(client, device.get(options, **wrong)).status_code == 401
    assert "budgie_session" not in client.cookies
    # The challenge is used up even though the check failed
    assert sign_in(client, device.get(options)).status_code == 401
    assert sign_in(client, device.get(login_options(client))).status_code == 200


def test_sign_in_challenge_reuse_and_expiry(admin):
    device, _ = add_passkey(admin)
    client = TestClient(app)
    options = login_options(client)
    token = client.cookies["budgie_challenge"]
    assert sign_in(client, device.get(options)).status_code == 200
    replay = TestClient(app)
    replay.cookies.set("budgie_challenge", token)
    assert sign_in(replay, device.get(options)).status_code == 401
    assert sign_in(TestClient(app), device.get(options)).status_code == 401

    options = login_options(client)
    with SessionLocal() as db:
        db.scalar(select(AuthChallenge)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert sign_in(client, device.get(options)).status_code == 401


def test_sign_in_unknown_or_foreign_credential(admin):
    device, passkey_id = add_passkey(admin)
    client = TestClient(app)
    stranger = Authenticator()
    assert sign_in(client, stranger.get(login_options(client))).status_code == 401

    handle, device.user_handle = device.user_handle, b"x" * 32
    assert sign_in(client, device.get(login_options(client))).status_code == 401
    device.user_handle = handle

    with SessionLocal() as db:
        db.get(Passkey, passkey_id).sign_count = 1000
        db.commit()
    assert sign_in(client, device.get(login_options(client))).status_code == 401  # counter went backwards

    with SessionLocal() as db:
        passkey = db.get(Passkey, passkey_id)
        passkey.sign_count, passkey.rp_id = 0, "old.example"
        db.commit()
    assert sign_in(client, device.get(login_options(client))).status_code == 401


@pytest.mark.parametrize(
    "credential",
    [
        {},
        {"id": 1},
        {"id": "a", "rawId": "a", "type": "public-key", "response": {}},
        {
            "id": "%%%",
            "rawId": "%%%",
            "type": "public-key",
            "response": {"clientDataJSON": "e30", "authenticatorData": "e30", "signature": "e30"},
        },
        {
            "id": "ä",
            "rawId": "ä",
            "type": "public-key",
            "response": {"clientDataJSON": "ä", "attestationObject": "ä"},
        },
    ],
)
def test_malformed_credential(admin, credential):
    client = TestClient(app)
    login_options(client)
    assert sign_in(client, credential).status_code == 401
    register_options(admin)
    assert register(admin, credential).status_code == 400


def test_broken_contents_of_a_known_credential(admin):
    device, _ = add_passkey(admin)
    client = TestClient(app)
    for field in ("clientDataJSON", "authenticatorData", "signature"):
        for value in ("", "AAAA", "W10"):
            credential = device.get(login_options(client))
            credential["response"][field] = value
            assert sign_in(client, credential).status_code == 401, (field, value)
    for value in ("", "AAAA", "oA"):
        credential = Authenticator().create(register_options(admin))
        credential["response"]["attestationObject"] = value
        assert register(admin, credential).status_code == 400, value


@pytest.mark.parametrize("wrong", [{"origin": "https://evil.example"}, {"rp_id": "evil.example"}, {"verified": False}])
def test_registration_refused(admin, wrong):
    options = register_options(admin)
    device = Authenticator()
    assert register(admin, device.create(options, **wrong)).status_code == 400
    assert register(admin, device.create(options)).status_code == 400  # challenge used up
    assert admin.get("/api/auth/security").json()["passkeys"] == []


def test_registration_name(admin):
    credential = Authenticator().create(register_options(admin))
    assert register(admin, credential, "   ").status_code == 422
    assert register(admin, credential, "x" * 101).status_code == 422
    assert register(admin, credential, "x" * 100).status_code == 201


def test_challenge_purposes_are_separate(admin):
    device, _ = add_passkey(admin)
    add_user(admin)
    kim, _ = login("kim")

    # A registration challenge cannot sign in, a sign-in challenge cannot register
    options = register_options(admin)
    assert sign_in(admin, device.get(options)).status_code == 401
    mixed = {**login_options(admin), "user": options["user"]}
    assert register(admin, Authenticator().create(mixed)).status_code == 400

    # A registration challenge belongs to the user who asked for it
    options = register_options(admin)
    kim.cookies.set("budgie_challenge", admin.cookies["budgie_challenge"])
    assert register(kim, Authenticator().create(options)).status_code == 400
    assert register(admin, Authenticator().create(options)).status_code == 201

    # The challenge of the password step is no passkey challenge
    enable_totp(admin, _RealClock())
    waiting, _ = login()
    assert sign_in(waiting, device.get(options)).status_code == 401
    assert register(admin, Authenticator().create(options)).status_code == 400
    r = waiting.post("/api/auth/login/second-factor", json={"code": "nope"})
    assert r.json()["detail"] != {"code": "login_expired"} and r.status_code == 401
    login_options(kim)
    r = kim.post("/api/auth/login/second-factor", json={"code": "nope"})
    assert r.json()["detail"]["code"] == "login_expired"


def test_delete_passkey(admin):
    device, passkey_id = add_passkey(admin)
    add_user(admin)
    kim, _ = login("kim")
    r = kim.delete(f"/api/auth/passkeys/{passkey_id}")
    assert r.status_code == 404
    r = admin.delete("/api/auth/passkeys/99999")
    assert r.status_code == 404
    r = admin.delete(f"/api/auth/passkeys/{passkey_id}")
    assert r.status_code == 204
    assert admin.get("/api/auth/security").json()["passkeys"] == []
    client = TestClient(app)
    assert sign_in(client, device.get(login_options(client))).status_code == 401


def test_configured_origin(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "origin", "https://budgie.example.lan:8443/")
    options = register_options(admin)
    assert options["rp"]["id"] == "budgie.example.lan"
    device = Authenticator()
    where = {"origin": "https://budgie.example.lan:8443", "rp_id": "budgie.example.lan"}
    assert register(admin, device.create(options, **where)).status_code == 201
    client = TestClient(app)
    assert sign_in(client, device.get(login_options(client), **where)).status_code == 200

    monkeypatch.setattr(get_settings(), "origin", "nonsense")
    assert client.post("/api/auth/passkey/login/options").status_code == 400


def test_port_of_the_host_header_is_ignored(admin):
    headers = {"Host": "testserver:8443"}
    device = Authenticator()

    def options():
        r = admin.post("/api/auth/passkeys/options", json={"password": PASSWORD}, headers=headers)
        return r.json()

    def add(origin):
        body = {"name": "Phone", "credential": device.create(options(), origin=origin)}
        return admin.post("/api/auth/passkeys", json=body, headers=headers)

    assert add("https://testserver:8443").status_code == 400
    assert add("https://testserver").status_code == 201

    client = TestClient(app)
    for origin, status in (("https://testserver:8443", 401), ("https://testserver", 200)):
        request = client.post("/api/auth/passkey/login/options", headers=headers).json()
        credential = device.get(request, origin=origin)
        r = client.post("/api/auth/passkey/login", json={"credential": credential}, headers=headers)
        assert r.status_code == status, origin
