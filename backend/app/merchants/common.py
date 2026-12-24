"""Helpers shared by the merchant export parsers (Amazon, PayPal)."""

from __future__ import annotations

import csv
import io
import lzma
import re
import tempfile
import zipfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import BinaryIO

from ..text import UMLAUTS

# Zip-bomb guards
MAX_MEMBER_BYTES = 50 * 1024 * 1024  # per CSV file; larger ones are skipped
MAX_ZIP_DEPTH = 2  # ZIP inside ZIP inside ZIP
MAX_TOTAL_BYTES = 200 * 1024 * 1024  # all CSV data read from one upload
MAX_NESTED_TOTAL_BYTES = 2 * 1024**3  # all nested archives of one upload, unpacked to temporary files
CHUNK_BYTES = 1024 * 1024

# Raised by zipfile and the decompressors for damaged, encrypted or unsupported archives and members
_CORRUPT = (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, NotImplementedError, RuntimeError, OSError)

NO_VALUE = {"", "not available", "not applicable", "n/a", "na", "none", "null"}


class UnknownFormatError(ValueError):
    """The upload is not a recognizable order export."""


class FileTooLargeError(ValueError):
    """An uploaded CSV file exceeds `limit` bytes."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"file is larger than {limit} bytes")
        self.limit = limit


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
    counterparty: str | None = None  # PayPal: the merchant that was paid
    bank_reference: str | None = None  # PayPal: reference of the bank debit
    items: list[ParsedItem] = field(default_factory=list)


@dataclass
class ParsedExport:
    orders: list[ParsedOrder]
    refunds: dict[str, Decimal]  # order number → refunded amount


# --- Values ---------------------------------------------------------------


def clean(value: str | None) -> str | None:
    """Stripped text, or None for empty and "not available" style values."""
    if value is None:
        return None
    value = value.strip()
    return None if value.lower() in NO_VALUE else value


def parse_number(value: str | None) -> Decimal | None:
    """Amount from "12.99", "12,99", "1.234,56", "1,234.56", "-5,00" or "€ 12,99 EUR"."""
    text = clean(value)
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
_SLASH_DATE = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")


def slash_order(values: list[str | None], default_day_first: bool = False) -> bool:
    """Whether "03/04/2025" style dates in a column are day first: any unambiguous value decides, else the default."""
    for value in values:
        if m := _SLASH_DATE.match(value or ""):
            first, second = int(m[1]), int(m[2])
            if first > 12 >= second:
                return True
            if second > 12 >= first:
                return False
    return default_day_first


def parse_date(value: str | None, day_first: bool = False) -> date | None:
    """The date part of an ISO date(time), "04.03.2025" or "03/04/2025"; no timezone shift.

    Slash dates are US style (month first) unless `day_first` is set or the value is unambiguous.
    """
    text = clean(value)
    if text is None:
        return None
    try:
        if m := _ISO_DATE.match(text):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := _DE_DATE.match(text):
            return date(int(m[3]), int(m[2]), int(m[1]))
        if m := _SLASH_DATE.match(text):
            first, second, year = int(m[1]), int(m[2]), int(m[3])
            if first > 12:
                day_first = True
            elif second > 12:
                day_first = False
            return date(year, second, first) if day_first else date(year, first, second)
    except ValueError:
        return None
    return None


def compact(header: str) -> str:
    """Header in comparable form: lowercase, umlauts spelled out, only letters and digits."""
    return re.sub(r"[^a-z0-9]", "", header.strip().lower().translate(UMLAUTS))


def column_index(header: list[str], aliases: Mapping[str, Sequence[str]]) -> dict[str, int]:
    """Column number per field, found by the first of the field's aliases (compacted names) in the header."""
    index: dict[str, int] = {}
    for i, h in enumerate(header):
        index.setdefault(compact(h), i)
    found: dict[str, int] = {}
    for key, names in aliases.items():
        for alias in names:
            if alias in index:
                found[key] = index[alias]
                break
    return found


# --- ZIP ------------------------------------------------------------------


@dataclass
class _Budget:
    """Bytes that may still be unpacked from one upload."""

    csv: int
    nested: int


def _unpack(zf: zipfile.ZipFile, info: zipfile.ZipInfo, target: BinaryIO, limit: int) -> tuple[bool, int]:
    """Copies a member to `target` in chunks, up to `limit` bytes (the header size may lie).

    Returns whether the member was copied completely, and the number of bytes unpacked either way.
    """
    size = 0
    if info.file_size > limit:
        return False, size
    try:
        source = zf.open(info)
    except _CORRUPT:
        return False, size
    with source:
        while True:
            try:
                chunk = source.read(CHUNK_BYTES)
            except _CORRUPT:
                return False, size
            if not chunk:
                return True, size
            size += len(chunk)
            if size > limit:
                return False, size
            target.write(chunk)  # errors writing the temporary file are not the archive's fault


def _walk_zip(file: BinaryIO, wanted: Callable[[str], bool], depth: int, budget: _Budget) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    try:
        zf = zipfile.ZipFile(file)
    except (*_CORRUPT, ValueError):
        return found
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if name.lower().endswith(".zip") and depth < MAX_ZIP_DEPTH:
                with tempfile.TemporaryFile() as nested:
                    complete, size = _unpack(zf, info, nested, budget.nested)
                    budget.nested -= size
                    if complete:
                        nested.seek(0)
                        found += _walk_zip(nested, wanted, depth + 1, budget)
            elif wanted(name):
                data = io.BytesIO()
                complete, size = _unpack(zf, info, data, min(MAX_MEMBER_BYTES, budget.csv))
                budget.csv -= size
                if complete:
                    found.append((name, data.getvalue()))
    return found


def read_upload(upload: bytes | BinaryIO, wanted: Callable[[str], bool]) -> tuple[bool, list[tuple[str, bytes]]]:
    """Whether the upload is a ZIP, and the files to parse as (name, content).

    From a ZIP (including nested ZIPs) only the members whose name satisfies `wanted` are
    decompressed. Anything else is taken as a single CSV file (with an empty name).
    Raises FileTooLargeError if such a plain file is larger than MAX_MEMBER_BYTES.
    """
    file = io.BytesIO(upload) if isinstance(upload, bytes) else upload
    file.seek(0)
    is_zip = file.read(2) == b"PK"
    file.seek(0)
    if is_zip:
        return True, _walk_zip(file, wanted, 0, _Budget(csv=MAX_TOTAL_BYTES, nested=MAX_NESTED_TOTAL_BYTES))
    raw = file.read(MAX_MEMBER_BYTES + 1)
    if len(raw) > MAX_MEMBER_BYTES:
        raise FileTooLargeError(MAX_MEMBER_BYTES)
    return False, [("", raw)]


# --- CSV ------------------------------------------------------------------


def decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_rows(raw: bytes, delimiters: str = ",;") -> tuple[list[str], list[list[str]]]:
    """Header and rows of a CSV file; the delimiter is the candidate that splits the header line into most fields."""
    text = decode(raw)
    first = text.split("\n", 1)[0]
    delimiter = max(delimiters, key=lambda d: len(next(csv.reader([first], delimiter=d), [])))
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = [r for r in reader if any(c.strip() for c in r)]
    if not rows:
        return [], []
    return rows[0], rows[1:]
