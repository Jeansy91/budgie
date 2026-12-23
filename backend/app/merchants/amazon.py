"""Parser for Amazon's personal data export ("Request my data" → "Your Orders").

The export is a ZIP (sometimes with nested ZIPs) containing CSV files, or the
order-history CSV on its own. Amazon changed the layout in February 2026: the
columns are sorted alphabetically and several headers were renamed, so columns
are always mapped by header name, never by position.

Only data needed to recognise an order is read: order number, date, total,
status, payment type and the line items. Addresses, buyer names, gift fields
and tracking numbers are never looked at, let alone stored.
"""

from __future__ import annotations

import fnmatch
from datetime import date
from decimal import Decimal
from typing import BinaryIO

from .common import (
    ParsedExport,
    ParsedItem,
    ParsedOrder,
    UnknownFormatError,
    clean,
    compact,
    parse_date,
    parse_number,
    read_rows,
    read_upload,
)

__all__ = [
    "ParsedExport",
    "ParsedItem",
    "ParsedOrder",
    "UnknownFormatError",
    "parse_date",
    "parse_export",
    "parse_number",
]

HISTORY_PATTERNS = ("retail.orderhistory*.csv", "order history*.csv")
REFUND_PATTERNS = ("retail.ordersreturned.payments*.csv", "retail.customerreturns*.csv", "refund details*.csv")

# Field → accepted headers (compact form), in order of preference
ALIASES: dict[str, tuple[str, ...]] = {
    "order": ("orderid", "ordernumber"),
    "date": ("orderdate", "date"),
    "currency": ("currency",),
    "total": ("totalowed", "totalamount", "total", "amount"),
    "quantity": ("quantity", "originalquantity"),
    "payment": ("paymentinstrumenttype", "paymentmethodtype", "paymentmethod"),
    "status": ("orderstatus", "status"),
    "name": ("productname", "items", "item"),
    "asin": ("asin",),
    "ship_date": ("shipdate",),
}
REFUND_ORDER = ("orderid", "ordernumber")
REFUND_AMOUNT = ("refundamount", "amountrefunded", "refundedamount", "totalrefundamount")


# --- CSV ------------------------------------------------------------------


def _column_index(header: list[str]) -> dict[str, int]:
    index: dict[str, int] = {}
    for i, h in enumerate(header):
        index.setdefault(compact(h), i)
    found: dict[str, int] = {}
    for key, aliases in ALIASES.items():
        for alias in aliases:
            if alias in index:
                found[key] = index[alias]
                break
    return found


def _is_history(columns: dict[str, int]) -> bool:
    return {"order", "date", "total"} <= columns.keys()


def parse_history_rows(header: list[str], rows: list[list[str]]) -> list[tuple[str, date, dict[str, str | None]]]:
    """Line rows of an order-history file as (order number, order date, raw fields)."""
    columns = _column_index(header)
    if not _is_history(columns):
        return []
    out = []
    for row in rows:

        def cell(key: str, row: list[str] = row) -> str | None:
            i = columns.get(key)
            return row[i] if i is not None and i < len(row) else None

        number = clean(cell("order"))
        order_date = parse_date(cell("date"))
        if number is None or order_date is None:
            continue
        out.append((number, order_date, {k: cell(k) for k in ALIASES}))
    return out


def _parse_refunds(raw: bytes) -> dict[str, Decimal]:
    header, rows = read_rows(raw)
    index: dict[str, int] = {}
    for i, h in enumerate(header):
        index.setdefault(compact(h), i)
    order_i = next((index[a] for a in REFUND_ORDER if a in index), None)
    amount_i = next((index[a] for a in REFUND_AMOUNT if a in index), None)
    if order_i is None or amount_i is None:
        return {}
    refunds: dict[str, Decimal] = {}
    for row in rows:
        if max(order_i, amount_i) >= len(row):
            continue
        number = clean(row[order_i])
        amount = parse_number(row[amount_i])
        if number and amount:
            refunds[number] = refunds.get(number, Decimal(0)) + abs(amount)
    return refunds


# --- ZIP ------------------------------------------------------------------


def _matches(name: str, patterns: tuple[str, ...]) -> bool:
    base = name.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return any(fnmatch.fnmatchcase(base, p) for p in patterns)


# --- Entry point ----------------------------------------------------------


def parse_export(upload: bytes | BinaryIO) -> ParsedExport:
    """Orders (and refunds, if the export has them) from a ZIP or CSV upload.

    Raises UnknownFormatError if no order history can be recognized, and
    FileTooLargeError for an oversized CSV file.
    """
    is_zip, files = read_upload(upload, lambda name: _matches(name, HISTORY_PATTERNS + REFUND_PATTERNS))
    if is_zip:
        history_files = [data for name, data in files if _matches(name, HISTORY_PATTERNS)]
        refund_files = [data for name, data in files if not _matches(name, HISTORY_PATTERNS)]
        if not history_files:
            raise UnknownFormatError("no order history in the archive")
    else:
        history_files, refund_files = [data for _, data in files], []

    lines: list[tuple[str, date, dict[str, str | None]]] = []
    recognized = False
    for data in history_files:
        header, rows = read_rows(data)
        if _is_history(_column_index(header)):
            recognized = True
            lines += parse_history_rows(header, rows)
    if not recognized:
        raise UnknownFormatError("not an order history")

    orders: dict[str, ParsedOrder] = {}
    for number, order_date, f in lines:
        total_line = parse_number(f["total"])
        order = orders.get(number)
        if order is None:
            currency = (clean(f["currency"]) or "EUR").upper()[:3]
            order = orders[number] = ParsedOrder(
                order_number=number,
                order_date=order_date,
                total=Decimal(0),
                currency=currency,
                status=(clean(f["status"]) or "")[:100],
                payment_method=(clean(f["payment"]) or "")[:100],
            )
        if total_line is not None:
            order.total += total_line
        name = clean(f["name"])
        if name is not None:
            quantity = parse_number(f["quantity"])
            asin = clean(f["asin"])
            order.items.append(
                ParsedItem(
                    name=name,
                    asin=asin[:20] if asin else None,
                    quantity=max(int(quantity), 1) if quantity is not None else 1,
                    amount=total_line,
                    ship_date=parse_date(f["ship_date"]),
                )
            )

    refunds: dict[str, Decimal] = {}
    for data in refund_files:
        for number, amount in _parse_refunds(data).items():
            if number in orders:
                refunds[number] = refunds.get(number, Decimal(0)) + amount
    return ParsedExport(orders=list(orders.values()), refunds=refunds)
