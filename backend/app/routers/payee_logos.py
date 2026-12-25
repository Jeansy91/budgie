"""Own logos for payees, per household."""

import base64
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from ..deps import DB, CurrentUser
from ..i18n import http_error
from ..logos import fetch, images
from ..logos.normalize import normalize
from ..models import PayeeLogo, User
from ..schemas import PayeeLogoFetchIn, PayeeLogoFetchOut, PayeeLogoOut

router = APIRouter(prefix="/payee-logos", tags=["payee-logos"])


def _out(logo) -> PayeeLogoOut:
    return PayeeLogoOut(
        id=logo.id,
        pattern=logo.pattern,
        source_host=logo.source_host,
        version=str(int(logo.updated_at.timestamp() * 1_000_000)),
    )


def _get_logo(db: DB, user: User, logo_id: int) -> PayeeLogo:
    logo = db.get(PayeeLogo, logo_id)
    if logo is None or logo.household_id != user.household_id:
        raise http_error(status.HTTP_404_NOT_FOUND, "logos.not_found")
    return logo


@router.get("", response_model=list[PayeeLogoOut])
def list_logos(db: DB, user: CurrentUser):
    rows = db.execute(
        select(PayeeLogo.id, PayeeLogo.pattern, PayeeLogo.source_host, PayeeLogo.updated_at)
        .where(PayeeLogo.household_id == user.household_id)
        .order_by(PayeeLogo.pattern)
    )
    return [_out(row) for row in rows]


@router.get("/{logo_id}/image", response_class=Response)
def logo_image(logo_id: int, db: DB, user: CurrentUser):
    # The URL carries the version (?v=…), so the browser may keep the image
    return Response(
        _get_logo(db, user, logo_id).image,
        media_type="image/png",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, max-age=31536000, immutable",
        },
    )


@router.post("/fetch", response_model=PayeeLogoFetchOut)
async def fetch_logo(data: PayeeLogoFetchIn, user: CurrentUser):
    """Fetches the icon of a website; the browser converts it. Nothing is stored."""
    try:
        icon = await fetch.fetch_icon(data.website)
    except fetch.InvalidAddress:
        raise http_error(status.HTTP_400_BAD_REQUEST, "logos.invalid_address") from None
    except fetch.Blocked:  # before NoIcon, its base class
        raise http_error(status.HTTP_404_NOT_FOUND, "logos.blocked") from None
    except fetch.NoIcon:
        raise http_error(status.HTTP_404_NOT_FOUND, "logos.no_icon") from None
    except fetch.Busy:
        raise http_error(status.HTTP_429_TOO_MANY_REQUESTS, "logos.busy") from None
    return PayeeLogoFetchOut(
        image=base64.b64encode(icon.data).decode("ascii"), media_type=icon.media_type, source_host=icon.source_host
    )


def _source_host(value: str | None) -> str | None:
    """The host comes back from the client: keep it only if it is a plain host name."""
    try:
        return fetch.check_host(value) if value else None
    except fetch.InvalidAddress:
        return None


@router.post("", response_model=PayeeLogoOut)
def save_logo(
    db: DB,
    user: CurrentUser,
    pattern: Annotated[str, Form(max_length=1000)],
    file: Annotated[UploadFile, File()],
    source_host: Annotated[str | None, Form(max_length=300)] = None,
):
    """Creates the logo for a pattern or replaces the one that has it. Takes a PNG of at most 256×256."""
    pattern = normalize(pattern)
    column_length = PayeeLogo.__table__.c.pattern.type.length  # type: ignore[attr-defined]
    if not 2 <= len(pattern) <= column_length:
        raise http_error(status.HTTP_400_BAD_REQUEST, "logos.invalid_pattern")
    try:
        png = images.clean_png(file.file.read(images.MAX_PNG_BYTES + 1))
    except images.LogoImageError as exc:
        code = status.HTTP_413_CONTENT_TOO_LARGE if exc.key == "logos.too_large" else status.HTTP_400_BAD_REQUEST
        raise http_error(code, exc.key) from None
    statement = insert(PayeeLogo).values(
        household_id=user.household_id, pattern=pattern, image=png, source_host=_source_host(source_host)
    )
    logo = db.scalars(
        statement.on_conflict_do_update(
            index_elements=[PayeeLogo.household_id, PayeeLogo.pattern],
            set_={
                "image": statement.excluded.image,
                "source_host": statement.excluded.source_host,
                "updated_at": func.now(),
            },
        ).returning(PayeeLogo)
    ).one()
    out = _out(logo)
    db.commit()
    return out


@router.delete("/{logo_id}", status_code=204)
def delete_logo(logo_id: int, db: DB, user: CurrentUser):
    db.delete(_get_logo(db, user, logo_id))
    db.commit()
