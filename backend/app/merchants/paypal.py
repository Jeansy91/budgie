"""Parser for PayPal's activity report ("Aktivitäten" → "Herunterladen" → CSV).

PayPal has no API for private accounts, so the user downloads the activity
report and uploads it here. A purchase paid by direct debit shows up as
several rows: the payment itself (merchant name, negative amount) and a bank
funding row ("Bankgutschrift auf PayPal-Konto") that points to the payment via
the related transaction code and may carry the bank reference, which is also
printed on the bank statement. Foreign-currency payments add currency
conversion rows, refunds come as separate positive rows.

Columns are mapped by header name (German or English, never by position).
Only what is needed to recognise a payment is read: transaction code, date,
merchant name, item title, amounts, currency, status, type, funding source
and bank reference. E-mail addresses, shipping addresses, phone numbers and
notes are never looked at, let alone stored.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .common import (
    MAX_MEMBER_BYTES,
    MAX_TOTAL_BYTES,
    MAX_ZIP_DEPTH,
    ParsedExport,
    ParsedItem,
    ParsedOrder,
    UnknownFormatError,
    clean,
    compact,
    parse_date,
    parse_number,
    read_rows,
    slash_order,
)

# Field → accepted headers (compact form: lowercase, umlauts spelled out, letters and digits only)
ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("datum", "date"),
    "name": ("name",),
    "type": ("typ", "type", "beschreibung", "description"),
    "status": ("status",),
    "currency": ("waehrung", "currency"),
    "gross": ("brutto", "gross"),
    "txid": ("transaktionscode", "transactionid", "transaktionsnummer"),
    "ref": ("zugehoerigertransaktionscode", "referencetxnid", "referencetransactionid"),
    "bank_ref": ("bankreferenz", "bankreferenzid", "bankreferenceid", "bankreference"),
    "source": ("zahlungsquelle", "paymentsource"),
    "title": ("artikelbezeichnung", "itemtitle"),
    "impact": ("auswirkungaufguthaben", "balanceimpact"),
}
REQUIRED = ("date", "name", "gross", "txid")
GERMAN_HEADERS = {"datum", "brutto", "waehrung", "uhrzeit", "zeitzone", "transaktionscode"}

# Types (compact form) that are never a purchase
_REFUND = ("rueckzahlung", "refund", "erstattung", "reversal", "rueckbuchung", "chargeback")
_CONVERSION = ("waehrungsumrechnung", "currencyconversion")
_FUNDING = ("bankgutschrift", "bankdeposit", "addfunds", "guthabenaufladen")
_WITHDRAWAL = ("abbuchung", "withdraw", "auszahlung")
_OTHER = ("autorisierung", "authorization", "authorisation", "genehmigung", "gebuehr", "fee")
# "Zahlung im Einzugsverfahren": PayPal debits the bank account directly
_DIRECT_DEBIT = ("einzugsverfahren", "directdebit")

BANK = "Bank"


@dataclass
class _Row:
    txid: str
    date: date
    name: str
    type: str
    status: str
    currency: str
    gross: Decimal
    ref: str | None
    bank_ref: str | None
    source: str | None
    title: str | None
    impact: str | None  # "debit", "credit", "memo" or None

    @property
    def kind(self) -> str:
        t = compact(self.type)
        if self.impact == "memo":
            return "memo"
        for kind, words in (
            ("refund", _REFUND),
            ("conversion", _CONVERSION),
            ("funding", _FUNDING),
            ("withdrawal", _WITHDRAWAL),
            ("other", _OTHER),
        ):
            if any(w in t for w in words):
                return kind
        return "payment"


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


def _impact(value: str | None) -> str | None:
    text = compact(value or "")
    if text.startswith(("soll", "debit")):
        return "debit"
    if text.startswith(("haben", "credit")):
        return "credit"
    if text.startswith("memo"):
        return "memo"
    return None


def _rows_of(raw: bytes) -> list[_Row] | None:
    """Rows of one CSV file; None if it is not a PayPal activity report."""
    header, rows = read_rows(raw, ",;\t")
    columns = _column_index(header)
    if not all(k in columns for k in REQUIRED):
        return None
    german = bool(GERMAN_HEADERS & {compact(h) for h in header})
    cells = [{k: (r[i] if i < len(r) else None) for k, i in columns.items()} for r in rows]
    day_first = slash_order([c["date"] for c in cells], german)
    out = []
    for c in cells:
        txid = clean(c.get("txid"))
        day = parse_date(c.get("date"), day_first)
        gross = parse_number(c.get("gross"))
        if txid is None or day is None or gross is None:
            continue
        out.append(
            _Row(
                txid=txid[:40],
                date=day,
                name=clean(c.get("name")) or "",
                type=clean(c.get("type")) or "",
                status=(clean(c.get("status")) or "")[:100],
                currency=(clean(c.get("currency")) or "EUR").upper()[:3],
                gross=gross,
                ref=(clean(c.get("ref")) or "")[:40] or None,
                bank_ref=(clean(c.get("bank_ref")) or "")[:40] or None,
                source=(clean(c.get("source")) or "")[:100] or None,
                title=clean(c.get("title")),
                impact=_impact(c.get("impact")),
            )
        )
    return out


# --- ZIP ------------------------------------------------------------------


def _csv_files(raw: bytes, depth: int, budget: list[int]) -> list[bytes]:
    """All CSV files in a ZIP, including nested ZIPs. Nothing is written to disk."""
    found: list[bytes] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        return found
    with zf:
        for info in zf.infolist():
            name = info.filename.lower()
            is_zip = name.endswith(".zip") and depth < MAX_ZIP_DEPTH
            if info.is_dir() or info.file_size > MAX_MEMBER_BYTES or budget[0] <= 0:
                continue
            if not (is_zip or name.endswith(".csv")):
                continue
            try:
                with zf.open(info) as f:
                    data = f.read(MAX_MEMBER_BYTES + 1)  # the header size may lie
            except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError):
                continue
            if len(data) > MAX_MEMBER_BYTES:
                continue
            budget[0] -= len(data)
            found += _csv_files(data, depth + 1, budget) if is_zip else [data]
    return found


# --- Entry point ----------------------------------------------------------


def parse_export(raw: bytes) -> ParsedExport:
    """Payments (and refunds) from a PayPal activity CSV or a ZIP containing it.

    Raises UnknownFormatError if no activity report can be recognized.
    """
    files = _csv_files(raw, 0, [MAX_TOTAL_BYTES]) if raw[:2] == b"PK" else [raw]
    rows: list[_Row] = []
    recognized = False
    for data in files:
        parsed = _rows_of(data)
        if parsed is not None:
            recognized = True
            rows += parsed
    if not recognized:
        raise UnknownFormatError("not a PayPal activity report")
    return _build(rows)


def _build(rows: list[_Row]) -> ParsedExport:
    by_id = {r.txid: r for r in rows}
    related: dict[str, list[_Row]] = defaultdict(list)  # transaction code → rows pointing to it
    for r in rows:
        if r.ref:
            related[r.ref].append(r)

    orders: dict[str, ParsedOrder] = {}
    for p in rows:
        if p.kind != "payment" or p.gross >= 0 or p.impact not in (None, "debit") or not p.name or p.txid in orders:
            continue
        linked = list(related.get(p.txid, ()))
        if p.ref and p.ref in by_id:
            linked.append(by_id[p.ref])
            linked += [r for r in related.get(p.ref, ()) if r is not p]
        funding = [r for r in linked if r.kind == "funding" and r.gross > 0]

        total, currency = abs(p.gross), p.currency
        if currency != "EUR":
            # What was actually debited: the EUR leg of the conversion, or else the bank funding
            eur = sum(
                (-r.gross for r in linked if r.kind == "conversion" and r.currency == "EUR" and r.gross < 0), Decimal(0)
            )
            if not eur:
                eur = sum((r.gross for r in funding if r.currency == "EUR"), Decimal(0))
            if eur:
                total, currency = eur, "EUR"

        bank_ref = p.bank_ref or next((r.bank_ref for r in funding if r.bank_ref), None)
        source = p.source or next((r.source for r in funding if r.source), None)
        if source is None and (funding or any(w in compact(p.type) for w in _DIRECT_DEBIT)):
            source = BANK
        orders[p.txid] = ParsedOrder(
            order_number=p.txid,
            order_date=p.date,
            total=total,
            currency=currency,
            status=p.status,
            payment_method=source or "",
            counterparty=p.name[:200],
            bank_reference=re.sub(r"\s+", "", bank_ref) if bank_ref else None,
            items=[ParsedItem(name=p.title)] if p.title else [],
        )

    refunds: dict[str, Decimal] = {}
    for r in rows:
        order = orders.get(r.ref or "")
        if order is None or r.kind != "refund" or r.gross <= 0:
            continue
        payment = by_id[order.order_number]
        # Refunds are booked in the currency of the payment; scale if the order total is in EUR
        amount = r.gross if r.currency == order.currency else r.gross * order.total / abs(payment.gross)
        refunds[order.order_number] = refunds.get(order.order_number, Decimal(0)) + amount
    return ParsedExport(orders=list(orders.values()), refunds=refunds)
