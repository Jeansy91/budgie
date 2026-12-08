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

import csv
import fnmatch
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_MEMBER_BYTES = 50 * 1024 * 1024  # zip-bomb guard: larger members are skipped
MAX_ZIP_DEPTH = 2  # ZIP inside ZIP inside ZIP
MAX_TOTAL_BYTES = 200 * 1024 * 1024  # everything read from one upload

HISTORY_PATTERNS = ("retail.orderhistory*.csv", "order history*.csv")
REFUND_PATTERNS = ("retail.ordersreturned.payments*.csv", "retail.customerreturns*.csv", "refund details*.csv")

NO_VALUE = {"", "not available", "not applicable", "n/a", "na", "none", "null"}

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


class UnknownFormatError(ValueError):
    """The upload is not a recognizable order export."""


@dataclass
class ParsedItem:
    name: str
    asin: str | None = None
    quantity: int = 1
    amount: Decimal | None = None
    ship_date: date | None = None


@dataclass
class ParsedOrder:
    order_number: str
    order_date: date
    total: Decimal
    currency: str = "EUR"
    status: str = ""
    payment_method: str = ""
    items: list[ParsedItem] = field(default_factory=list)


@dataclass
class ParsedExport:
    orders: list[ParsedOrder]
    refunds: dict[str, Decimal]  # order number → refunded amount


# --- Values ---------------------------------------------------------------


def _clean(value: str | None) -> str | None:
    """Stripped text, or None for empty and "not available" style values."""
    if value is None:
        return None
    value = value.strip()
    return None if value.lower() in NO_VALUE else value


def parse_number(value: str | None) -> Decimal | None:
    """Amount from "12.99", "12,99", "1.234,56", "1,234.56", "-5,00" or "€ 12,99 EUR"."""
    text = _clean(value)
    if text is None:
        return None
    negative = "-" in text or (text.startswith("(") and text.endswith(")"))
    digits = re.sub(r"[^\d.,]", "", text)
    if not re.search(r"\d", digits):
        return None
    last_dot, last_comma = digits.rfind("."), digits.rfind(",")
    if last_dot >= 0 and last_comma >= 0:
        decimal_sep = "." if last_dot > last_comma else ","
    elif last_comma >= 0:
        decimal_sep = "," if digits.count(",") == 1 else ""
    elif last_dot >= 0:
        decimal_sep = "." if digits.count(".") == 1 else ""
    else:
        decimal_sep = ""
    if decimal_sep:
        whole, _, frac = digits.rpartition(decimal_sep)
        digits = re.sub(r"[.,]", "", whole) + "." + frac
    else:
        digits = re.sub(r"[.,]", "", digits)
    try:
        number = Decimal(digits)
    except InvalidOperation:
        return None
    return -number if negative else number


_ISO_DATE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_DE_DATE = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)")
_US_DATE = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")


def parse_date(value: str | None) -> date | None:
    """The date part of an ISO date(time), "04.03.2025" or US "03/04/2025"; no timezone shift."""
    text = _clean(value)
    if text is None:
        return None
    try:
        if m := _ISO_DATE.match(text):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := _DE_DATE.match(text):
            return date(int(m[3]), int(m[2]), int(m[1]))
        if m := _US_DATE.match(text):
            return date(int(m[3]), int(m[1]), int(m[2]))
    except ValueError:
        return None
    return None


def _compact(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", header.strip().lower())


# --- CSV ------------------------------------------------------------------


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _read_rows(raw: bytes) -> tuple[list[str], list[list[str]]]:
    """Header and rows of a CSV file with sniffed delimiter."""
    text = _decode(raw)
    first = text.split("\n", 1)[0]
    delimiter = max(",;", key=lambda d: len(next(csv.reader([first], delimiter=d), [])))
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = [r for r in reader if any(c.strip() for c in r)]
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _column_index(header: list[str]) -> dict[str, int]:
    compact: dict[str, int] = {}
    for i, h in enumerate(header):
        compact.setdefault(_compact(h), i)
    found: dict[str, int] = {}
    for key, aliases in ALIASES.items():
        for alias in aliases:
            if alias in compact:
                found[key] = compact[alias]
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

        number = _clean(cell("order"))
        order_date = parse_date(cell("date"))
        if number is None or order_date is None:
            continue
        out.append((number, order_date, {k: cell(k) for k in ALIASES}))
    return out


def _parse_refunds(raw: bytes) -> dict[str, Decimal]:
    header, rows = _read_rows(raw)
    compact: dict[str, int] = {}
    for i, h in enumerate(header):
        compact.setdefault(_compact(h), i)
    order_i = next((compact[a] for a in REFUND_ORDER if a in compact), None)
    amount_i = next((compact[a] for a in REFUND_AMOUNT if a in compact), None)
    if order_i is None or amount_i is None:
        return {}
    refunds: dict[str, Decimal] = {}
    for row in rows:
        if max(order_i, amount_i) >= len(row):
            continue
        number = _clean(row[order_i])
        amount = parse_number(row[amount_i])
        if number and amount:
            refunds[number] = refunds.get(number, Decimal(0)) + abs(amount)
    return refunds


# --- ZIP ------------------------------------------------------------------


def _matches(name: str, patterns: tuple[str, ...]) -> bool:
    base = name.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return any(fnmatch.fnmatchcase(base, p) for p in patterns)


def _walk_zip(raw: bytes, depth: int, budget: list[int]) -> tuple[list[bytes], list[bytes]]:
    """History and refund CSV files in a ZIP, including nested ZIPs. Nothing is written to disk."""
    history: list[bytes] = []
    refunds: list[bytes] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        return history, refunds
    with zf:
        for info in zf.infolist():
            if info.is_dir() or info.file_size > MAX_MEMBER_BYTES or budget[0] <= 0:
                continue
            name = info.filename
            is_zip = name.lower().endswith(".zip") and depth < MAX_ZIP_DEPTH
            is_history = _matches(name, HISTORY_PATTERNS)
            is_refund = _matches(name, REFUND_PATTERNS)
            if not (is_zip or is_history or is_refund):
                continue
            try:
                with zf.open(info) as f:
                    data = f.read(MAX_MEMBER_BYTES + 1)  # the header size may lie
            except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError):
                continue
            if len(data) > MAX_MEMBER_BYTES:
                continue
            budget[0] -= len(data)
            if is_zip:
                h, r = _walk_zip(data, depth + 1, budget)
                history += h
                refunds += r
            elif is_history:
                history.append(data)
            else:
                refunds.append(data)
    return history, refunds


# --- Entry point ----------------------------------------------------------


def parse_export(raw: bytes) -> ParsedExport:
    """Orders (and refunds, if the export has them) from a ZIP or CSV upload.

    Raises UnknownFormatError if no order history can be recognized.
    """
    if raw[:2] == b"PK":
        history_files, refund_files = _walk_zip(raw, 0, [MAX_TOTAL_BYTES])
        if not history_files:
            raise UnknownFormatError("no order history in the archive")
    else:
        history_files, refund_files = [raw], []

    lines: list[tuple[str, date, dict[str, str | None]]] = []
    recognized = False
    for data in history_files:
        header, rows = _read_rows(data)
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
            currency = (_clean(f["currency"]) or "EUR").upper()[:3]
            order = orders[number] = ParsedOrder(
                order_number=number,
                order_date=order_date,
                total=Decimal(0),
                currency=currency,
                status=(_clean(f["status"]) or "")[:100],
                payment_method=(_clean(f["payment"]) or "")[:100],
            )
        if total_line is not None:
            order.total += total_line
        name = _clean(f["name"])
        if name is not None:
            quantity = parse_number(f["quantity"])
            asin = _clean(f["asin"])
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
