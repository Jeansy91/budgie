"""Time-based one-time passwords (RFC 6238: SHA-1, 6 digits, 30 s) and recovery codes."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

import segno

DIGITS = 6
PERIOD = 30
# Accepted clock difference in steps before and after the current one
WINDOW = 1

ISSUER = "Budgie"

RECOVERY_CODE_COUNT = 10
# 32 characters without the look-alikes l, o, 0 and 1: 12 of them are 60 bits
RECOVERY_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"


def new_secret() -> str:
    """160 random bits, base32 as authenticator apps expect it."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(key: bytes, step: int, digits: int = DIGITS) -> str:
    """HOTP value (RFC 4226) for a time step."""
    mac = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    number = struct.unpack(">I", mac[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10**digits).zfill(digits)


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // PERIOD)


def matching_step(secret: str, code: str, last_step: int | None, now: float | None = None) -> int | None:
    """The time step `code` belongs to, or None. Steps up to `last_step` are used up."""
    key = base64.b32decode(secret)
    step = current_step(now)
    match = None
    for candidate in range(step - WINDOW, step + WINDOW + 1):
        if hmac.compare_digest(code_at(key, candidate).encode(), code.encode()) and (
            last_step is None or candidate > last_step
        ):
            match = candidate
    return match


def otpauth_uri(secret: str, username: str) -> str:
    return f"otpauth://totp/{ISSUER}:{quote(username, safe='')}?secret={secret}&issuer={ISSUER}"


def qr_data_uri(uri: str) -> str:
    return segno.make(uri, micro=False).svg_data_uri(scale=4, border=4, dark="#000", light="#fff")


def new_recovery_codes() -> list[str]:
    def group() -> str:
        return "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))

    return ["-".join(group() for _ in range(3)) for _ in range(RECOVERY_CODE_COUNT)]


def hash_recovery_code(code: str) -> str:
    """Hash of the normalized code: case, spaces and dashes do not matter."""
    normalized = "".join(code.split()).replace("-", "").lower()
    return hashlib.sha256(normalized.encode()).hexdigest()
