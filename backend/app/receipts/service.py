"""Storing receipts, proposing categories for their items and applying them as shares.

Nothing here commits. Amounts are stored signed like the transaction.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from .. import splits
from ..config import get_settings
from ..deps import visible_account_ids
from ..i18n import http_error
from ..models import CategorySource, Receipt, ReceiptItem, ReceiptReadBy, ReceiptStatus, Transaction, User
from ..schemas import ReceiptItemIn, ReceiptItemOut, ReceiptOut
from . import detect, ocr, pdf
from .parse import MAX_ITEMS, MAX_NAME_LENGTH, ParsedReceipt, parse

log = logging.getLogger(__name__)

MAX_RECEIPTS = 20
MAX_FILENAME_LENGTH = 255


def name_key(name: str) -> str:
    """Item names that differ only in case and spacing are the same article."""
    return " ".join(name.split()).casefold()


def safe_filename(name: str | None, content_type: str) -> str:
    """The base name without control characters, at most 255 characters."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    # Drops control and format characters (line breaks, bidirectional overrides) and lone surrogates
    base = "".join(c for c in base if c.isprintable()).strip()
    if base.strip(".") == "":
        return f"receipt.{detect.EXTENSIONS[content_type]}"
    if len(base) > MAX_FILENAME_LENGTH:
        stem, dot, ext = base.rpartition(".")
        if dot and len(ext) <= 10:
            base = f"{stem[: MAX_FILENAME_LENGTH - len(ext) - 1]}.{ext}"
        else:
            base = base[:MAX_FILENAME_LENGTH]
    return base


def receipt_counts(db: Session, transaction_ids: Sequence[int]) -> dict[int, int]:
    if not transaction_ids:
        return {}
    rows = db.execute(
        select(Receipt.transaction_id, func.count(Receipt.id).label("number"))
        .where(Receipt.transaction_id.in_(transaction_ids))
        .group_by(Receipt.transaction_id)
    )
    return {row.transaction_id: row.number for row in rows}


def flip_receipt_signs(db: Session, transaction_id: int) -> None:
    """Keeps totals and items signed like the transaction after its sign changed."""
    receipts = select(Receipt.id).where(Receipt.transaction_id == transaction_id)
    db.execute(update(Receipt).where(Receipt.transaction_id == transaction_id).values(total=-Receipt.total))
    db.execute(update(ReceiptItem).where(ReceiptItem.receipt_id.in_(receipts)).values(amount=-ReceiptItem.amount))


@dataclass
class Reading:
    """What could be read from a file."""

    status: ReceiptStatus
    read_by: ReceiptReadBy | None = None
    parsed: ParsedReceipt | None = None


def recognize(data: bytes, content_type: str) -> Reading:
    """Text recognition on a photo or a PDF without text layer. Raises ocr.OcrError."""
    text = ocr.read_pdf(data) if content_type == detect.PDF else ocr.read_image(data)
    if not text.strip():
        return Reading(ReceiptStatus.no_text, ReceiptReadBy.ocr)
    return Reading(ReceiptStatus.parsed, ReceiptReadBy.ocr, parse(text, ocr=True))


def read(data: bytes, content_type: str) -> Reading:
    """Reads an uploaded file. Slow for photos and scans; call it without an open database transaction."""
    unread = Reading(ReceiptStatus.image)
    if content_type == detect.PDF:
        try:
            text = pdf.extract_text(data)
        except pdf.UnreadablePdf:
            return Reading(ReceiptStatus.unreadable)
        if text.strip():
            return Reading(ReceiptStatus.parsed, ReceiptReadBy.text, parse(text))
        unread = Reading(ReceiptStatus.no_text)
    if not get_settings().ocr_enabled:
        return unread
    try:
        return recognize(data, content_type)
    except ocr.OcrError as exc:
        # The upload must not get lost: the file is attached without items
        log.warning("Text recognition failed: %s", exc)
        return unread


def fill(receipt: Receipt, reading: Reading, t: Transaction) -> None:
    """Sets status and, if text was read, the parsed data and items of the receipt."""
    receipt.status = reading.status
    receipt.read_by = reading.read_by
    parsed = reading.parsed
    if parsed is None:
        return
    # Signed like the transaction: on an expense, what was bought is negative. A receipt that already
    # prints a negative total (return slip) keeps its direction relative to the transaction.
    printed = -1 if parsed.total is not None and parsed.total < 0 else 1
    sign = (-1 if t.amount < 0 else 1) * printed
    receipt.merchant = parsed.merchant
    receipt.receipt_date = parsed.date
    receipt.total = None if parsed.total is None else sign * parsed.total
    receipt.items = [
        ReceiptItem(
            position=i,
            name=item.name,
            name_key=name_key(item.name),
            quantity=item.quantity,
            amount=sign * item.amount,
        )
        for i, item in enumerate(parsed.items)
    ]


def build(data: bytes, content_type: str, filename: str | None, t: Transaction, reading: Reading) -> Receipt:
    """A new receipt for the transaction."""
    receipt = Receipt(
        transaction_id=t.id,
        filename=safe_filename(filename, content_type),
        content_type=content_type,
        size=len(data),
        data=data,
        applied=False,
    )
    fill(receipt, reading, t)
    return receipt


def can_read(receipt: Receipt) -> bool:
    """Whether text recognition can be run on an attached receipt."""
    return (
        get_settings().ocr_enabled
        and receipt.status in (ReceiptStatus.image, ReceiptStatus.no_text)
        and not receipt.applied
        and receipt.read_by != ReceiptReadBy.ocr
    )


def _learned(db: Session, user: User, keys: set[str]) -> dict[str, int]:
    """Category of the most recently applied item per name (one query, only visible accounts)."""
    if not keys:
        return {}
    rows = db.execute(
        select(ReceiptItem.name_key, ReceiptItem.category_id)
        .join(Receipt, Receipt.id == ReceiptItem.receipt_id)
        .join(Transaction, Transaction.id == Receipt.transaction_id)
        .where(
            ReceiptItem.name_key.in_(keys),
            ReceiptItem.category_id.is_not(None),
            Receipt.applied.is_(True),
            Transaction.account_id.in_(visible_account_ids(user)),
        )
        # Applying rewrites the items, so the highest ID is the latest decision
        .ext(distinct_on(ReceiptItem.name_key))
        .order_by(ReceiptItem.name_key, ReceiptItem.id.desc())
    )
    return {key: category_id for key, category_id in rows if category_id is not None}


def to_out(db: Session, user: User, t: Transaction, receipts: Sequence[Receipt]) -> list[ReceiptOut]:
    """Receipts with their items. Unapplied items carry a category proposal."""
    learned = _learned(db, user, {i.name_key for r in receipts if not r.applied for i in r.items})
    own = None if t.category_source == CategorySource.split else t.category_id

    def item_out(receipt: Receipt, item: ReceiptItem) -> ReceiptItemOut:
        category_id, source = item.category_id, None
        if receipt.applied:
            source = "manual" if category_id is not None else None
        elif item.name_key in learned:
            category_id, source = learned[item.name_key], "learned"
        elif own is not None:
            category_id, source = own, "transaction"
        return ReceiptItemOut(
            name=item.name,
            quantity=None if item.quantity is None else _plain(item.quantity),
            amount=item.amount,
            category_id=category_id,
            category_source=source,
        )

    return [
        ReceiptOut(
            id=r.id,
            transaction_id=r.transaction_id,
            filename=r.filename,
            content_type=r.content_type,
            size=r.size,
            created_at=r.created_at,
            status=r.status,
            read_by=r.read_by,
            can_read=can_read(r),
            merchant=r.merchant,
            receipt_date=r.receipt_date,
            total=r.total,
            applied=r.applied,
            items=[item_out(r, i) for i in r.items],
        )
        for r in receipts
    ]


def _plain(quantity: Decimal) -> Decimal:
    """2.000 -> 2, 0.530 -> 0.53 (the column has a fixed scale)."""
    text = f"{quantity:f}"
    return Decimal(text.rstrip("0").rstrip(".") if "." in text else text)


def apply(db: Session, household_id: int, t: Transaction, receipt: Receipt, items: Sequence[ReceiptItemIn]) -> None:
    """Stores the corrected items and turns them into shares, one per category."""
    if not items:
        raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.no_items")
    if len(items) > MAX_ITEMS:
        raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.too_many_items", max=MAX_ITEMS)
    rows: list[ReceiptItem] = []
    for position, item in enumerate(items):
        name = " ".join(item.name.replace("\x00", "").split())[:MAX_NAME_LENGTH]
        quantity = item.quantity
        if not name or not splits.valid_amount(item.amount):
            raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.bad_item")
        if quantity is not None and not (quantity.is_finite() and quantity.copy_abs() < 1_000_000_000):
            raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.bad_item")
        if item.category_id is None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.no_category")
        rows.append(
            ReceiptItem(
                position=position,
                name=name,
                name_key=name_key(name),
                quantity=quantity,
                amount=item.amount,
                category_id=item.category_id,
            )
        )
    if sum(r.amount for r in rows) != t.amount:
        raise http_error(status.HTTP_400_BAD_REQUEST, "receipts.sum_mismatch")
    splits.check_categories(db, household_id, {r.category_id for r in rows if r.category_id is not None})
    receipt.items = rows
    receipt.applied = True

    grouped: dict[int, list[ReceiptItem]] = {}
    for row in rows:
        assert row.category_id is not None  # noqa: S101 - checked above
        grouped.setdefault(row.category_id, []).append(row)
    shares = [
        splits.Share(category_id, total, ", ".join(r.name for r in group)[:MAX_NAME_LENGTH])
        for category_id, group in grouped.items()
        if (total := sum((r.amount for r in group), Decimal(0))) != 0
    ]
    if len(shares) >= 2 and len(shares) <= splits.MAX_SHARES:
        splits.set_shares(db, household_id, t, shares)
    elif len(shares) > splits.MAX_SHARES:
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.too_many", max=splits.MAX_SHARES)
    else:
        # Everything in one category (or all other categories add up to zero)
        only = shares[0].category_id if shares else next(iter(grouped))
        splits.assign_manual(db, household_id, t, only)
