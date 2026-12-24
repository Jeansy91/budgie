import logging
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import splits
from ..config import get_settings
from ..deps import DB, CurrentUser, get_transaction, visible_account_ids
from ..i18n import http_error, size_text
from ..models import Receipt, Transaction, User
from ..receipts import detect, ocr, service
from ..schemas import ReceiptApplyOut, ReceiptItemsIn, ReceiptOut
from ..serializers import transaction_out

router = APIRouter(tags=["receipts"])
log = logging.getLogger(__name__)

# Uploaded files are untrusted: nothing in them may load or run anything.
# `object-src` and `style-src` keep the PDF viewers of browsers working.
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; object-src 'self'; frame-ancestors 'self'"
)


def _get_receipt(db: Session, user: User, receipt_id: int) -> Receipt:
    receipt = db.scalar(
        select(Receipt)
        .join(Transaction, Transaction.id == Receipt.transaction_id)
        .where(Receipt.id == receipt_id, Transaction.account_id.in_(visible_account_ids(user)))
    )
    if receipt is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "receipts.not_found")
    return receipt


@router.get("/transactions/{transaction_id}/receipts", response_model=list[ReceiptOut])
def list_receipts(transaction_id: int, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    receipts = db.scalars(
        select(Receipt).where(Receipt.transaction_id == t.id).options(selectinload(Receipt.items)).order_by(Receipt.id)
    ).all()
    return service.to_out(db, user, t, receipts)


def _check_count(db: Session, transaction_id: int) -> None:
    if service.receipt_counts(db, [transaction_id]).get(transaction_id, 0) >= service.MAX_RECEIPTS:
        raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.too_many", max=service.MAX_RECEIPTS)


# Not async: reading and parsing run in the thread pool and do not block the event loop
@router.post("/transactions/{transaction_id}/receipts", response_model=ReceiptOut, status_code=201)
def upload_receipt(transaction_id: int, db: DB, user: CurrentUser, file: Annotated[UploadFile, File()]):
    get_transaction(db, user, transaction_id)
    _check_count(db, transaction_id)
    limit = get_settings().max_receipt_bytes
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise http_error(413, "receipts.too_large", limit=size_text(limit))
    content_type = detect.detect(data)
    if content_type is None:
        raise http_error(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "receipts.unsupported_type")
    # Reading takes a while: no database transaction stays open, and nothing is locked yet
    db.rollback()
    reading = service.read(data, content_type)
    t = get_transaction(db, user, transaction_id)
    splits.lock(db, t)
    _check_count(db, t.id)
    receipt = service.build(data, content_type, file.filename, t, reading)
    db.add(receipt)
    db.commit()
    return service.to_out(db, user, t, [receipt])[0]


@router.post("/receipts/{receipt_id}/read", response_model=ReceiptOut)
def read_receipt(receipt_id: int, db: DB, user: CurrentUser):
    """Runs text recognition on a receipt that was attached without being read."""
    receipt = _get_receipt(db, user, receipt_id)
    if not service.can_read(receipt):
        raise http_error(status.HTTP_409_CONFLICT, "receipts.cannot_read")
    data, content_type = receipt.data, receipt.content_type
    db.rollback()  # no open transaction while reading
    try:
        reading = service.recognize(data, content_type)
    except ocr.OcrError as exc:
        log.warning("Text recognition failed: %s", exc)
        raise http_error(status.HTTP_503_SERVICE_UNAVAILABLE, "receipts.read_failed") from exc
    receipt = _get_receipt(db, user, receipt_id)
    t = get_transaction(db, user, receipt.transaction_id)
    splits.lock(db, t)
    db.refresh(receipt)  # it may have been read or applied meanwhile
    if not service.can_read(receipt):
        raise http_error(status.HTTP_409_CONFLICT, "receipts.cannot_read")
    service.fill(receipt, reading, t)
    db.commit()
    return service.to_out(db, user, t, [receipt])[0]


@router.get("/receipts/{receipt_id}/file")
def receipt_file(receipt_id: int, db: DB, user: CurrentUser):
    receipt = _get_receipt(db, user, receipt_id)
    # ASCII fallback for old clients, the real name RFC 5987 encoded
    fallback = "".join(c if c.isascii() and (c.isalnum() or c in " ._-") else "_" for c in receipt.filename)
    disposition = f"inline; filename=\"{fallback}\"; filename*=UTF-8''{quote(receipt.filename, safe='')}"
    return Response(
        content=receipt.data,
        media_type=receipt.content_type,
        headers={
            "Content-Disposition": disposition,
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": CONTENT_SECURITY_POLICY,
        },
    )


@router.delete("/receipts/{receipt_id}", status_code=204)
def delete_receipt(receipt_id: int, db: DB, user: CurrentUser):
    """Deletes the file and its items. Shares of the transaction stay."""
    db.delete(_get_receipt(db, user, receipt_id))
    db.commit()


@router.put("/receipts/{receipt_id}/items", response_model=ReceiptApplyOut)
def apply_items(receipt_id: int, data: ReceiptItemsIn, db: DB, user: CurrentUser):
    """Stores the corrected items and applies their categories to the transaction."""
    receipt = _get_receipt(db, user, receipt_id)
    t = get_transaction(db, user, receipt.transaction_id)
    splits.lock(db, t)
    service.apply(db, user.household_id, t, receipt, data.items)
    db.commit()
    return ReceiptApplyOut(receipt=service.to_out(db, user, t, [receipt])[0], transaction=transaction_out(db, t))
