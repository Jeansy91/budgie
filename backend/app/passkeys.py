"""Passkeys (WebAuthn): options for the browser and verification of its answers.

Every passkey is discoverable and needs user verification, so it signs in on its own.
"""

import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from fastapi import Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import parse_authentication_credential_json, parse_registration_credential_json
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from .config import get_settings
from .i18n import http_error
from .models import Passkey, User
from .protection import lock_user

RP_NAME = "Budgie"
# Longest credential ID WebAuthn allows
_MAX_CREDENTIAL_ID = 1023


@dataclass
class RelyingParty:
    origin: str
    rp_id: str


def relying_party(request: Request) -> RelyingParty:
    """Origin the browser is expected to use: BUDGIE_ORIGIN, else HTTPS on the requested host name.

    Without BUDGIE_ORIGIN the port of the Host header is ignored, so only the default port works.
    """
    configured = get_settings().origin.strip().rstrip("/")
    try:
        host = urlsplit(configured or f"https://{request.headers.get('host', '')}").hostname
    except ValueError:
        host = None
    origin = configured or f"https://{host}"
    if not host:
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.passkey_origin")
    return RelyingParty(origin=origin, rp_id=host)


def registration_options(db: Session, user: User, rp: RelyingParty) -> tuple[dict[str, Any], bytes]:
    """Creation options and their challenge. The user row must be locked."""
    if user.webauthn_id is None:
        user.webauthn_id = secrets.token_bytes(32)
    existing = db.scalars(select(Passkey).where(Passkey.user_id == user.id, Passkey.rp_id == rp.rp_id))
    options = generate_registration_options(
        rp_id=rp.rp_id,
        rp_name=RP_NAME,
        user_id=user.webauthn_id,
        user_name=user.username,
        user_display_name=user.display_name,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(
                id=p.credential_id,
                transports=[AuthenticatorTransport(v) for v in p.transports] if p.transports else None,
            )
            for p in existing
        ],
    )
    return json.loads(options_to_json(options)), options.challenge


def verify_registration(
    credential: dict[str, Any], challenge: bytes, rp: RelyingParty, user: User, name: str
) -> Passkey:
    """The new passkey (not yet added to the session) if the browser's answer is valid."""
    try:
        transports = parse_registration_credential_json(credential).response.transports
        verified = verify_registration_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=rp.rp_id,
            expected_origin=rp.origin,
            require_user_verification=True,
        )
    except Exception as exc:  # untrusted input: the parsers raise more than their own exceptions
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.passkey_register_failed") from exc
    if len(verified.credential_id) > _MAX_CREDENTIAL_ID:
        raise http_error(status.HTTP_400_BAD_REQUEST, "auth.passkey_register_failed")
    return Passkey(
        user_id=user.id,
        credential_id=verified.credential_id,
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        transports=[v.value for v in transports] if transports else None,
        rp_id=rp.rp_id,
        name=name,
    )


def login_options(rp: RelyingParty) -> tuple[dict[str, Any], bytes]:
    """Request options without a list of credentials: the authenticator offers what it has."""
    options = generate_authentication_options(rp_id=rp.rp_id, user_verification=UserVerificationRequirement.REQUIRED)
    return json.loads(options_to_json(options)), options.challenge


def authenticate(db: Session, credential: dict[str, Any], challenge: bytes, rp: RelyingParty) -> User | None:
    """The user the passkey belongs to if the browser's answer is valid. Does not commit."""
    try:
        parsed = parse_authentication_credential_json(credential)
    except Exception:  # untrusted input: the parsers raise more than their own exceptions
        return None
    if len(parsed.raw_id) > _MAX_CREDENTIAL_ID:
        return None
    query = select(Passkey).where(Passkey.credential_id == parsed.raw_id)
    passkey = db.scalar(query)
    if passkey is None:
        return None
    user = lock_user(db, passkey.user_id)
    # Read again under the lock: a reset may have removed it, a parallel login raised the counter
    passkey = db.scalar(query.execution_options(populate_existing=True))
    if user is None or passkey is None or passkey.rp_id != rp.rp_id:
        return None
    handle = parsed.response.user_handle
    if handle is not None and handle != user.webauthn_id:
        return None
    try:
        verified = verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=rp.rp_id,
            expected_origin=rp.origin,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except Exception:
        return None
    passkey.sign_count = verified.new_sign_count
    passkey.last_used_at = datetime.now(UTC)
    return user
