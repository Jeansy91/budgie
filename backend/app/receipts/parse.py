"""Turns the text of a receipt or invoice into merchant, date, total and items.

Pure functions, German first plus basic English. Amounts keep the sign printed
on the receipt (purchases positive, discounts and returned deposits negative);
the service layer converts them to the sign of the transaction. Items are never
invented to make the sum fit.

Lines are split into whitespace separated tokens, and all patterns are applied
to single short tokens or are free of nested quantifiers, so the run time stays
linear even for hostile input.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

MAX_ITEMS = 300
MAX_LINE_LENGTH = 500
MAX_NAME_LENGTH = 255
MAX_MERCHANT_LENGTH = 100
MAX_TOKEN_LENGTH = 24
AMOUNT_LIMIT = Decimal("10000000000")  # Numeric(12, 2)

# 1,99  1.234,56  1,234.56  -0,25  1,00-  €1.99  1,99€  3,25A
_AMOUNT = re.compile(
    r"(?P<sign>-)?(?:€|EUR)?(?P<sign2>-)?"
    r"(?P<int>\d{1,3}(?:\.\d{3}){1,3}(?=,)|\d{1,3}(?:,\d{3}){1,3}(?=\.)|\d{1,10})"
    r"[.,](?P<dec>\d{2})"
    r"(?P<trail>-)?(?:€|EUR)?(?P<letter>[A-D])?\*?"
)
_CURRENCY = {"€", "EUR", "EURO"}
_TAX_LETTERS = {"A", "B", "C", "D"}
_UNITS = {"x", "×", "*", "stk", "stk.", "st", "st.", "stück"}

_QUANTITY_LINE = re.compile(
    r"(?P<qty>\d{1,4}(?:[.,]\d{1,3})?) ?(?:Stk\.?|St\.?|Stück|kg|g|l)? ?[x×*] ?"
    r"(?:(?:€|EUR) ?)?\d{1,6}[.,]\d{2}(?: ?(?:€|EUR))?(?: ?/ ?(?:kg|Stk\.?|St|l|100 ?g))?"
    r"(?: \d{1,6}[.,]\d{2}(?: ?[A-D])?)?",
    re.IGNORECASE,
)
_LEADING_QUANTITY = re.compile(r"(?P<qty>\d{1,3}) ?[x×] (?P<name>.*)")

# Lines that are never items
_SUBTOTAL = re.compile(r"\b(?:zwischensumme|sub[- ]?total|nettosumme|nettobetrag|summe netto|netto ?summe|übertrag)\b")
_TAX = re.compile(r"^[a-d] ?=|\b(?:mwst|ust|umsatzsteuer|mehrwertsteuer|vat|tax|steuer|netto|brutto)\b")
_PAYMENT = re.compile(
    r"^(?:geg\.|gegeben|bar\b|rückgeld|zurück\b|change\b|cash\b|visa\b|mastercard|maestro|girocard|ec[- ]|"
    r"kartenzahlung|kreditkarte|paypal|bezahlt|paid\b|zahlung|anzahlung|payment)"
)
_POINTS = re.compile(r"payback|\bpunkte\b|\bpoints\b|\bgespart\b|ersparnis|\bsie sparen\b|\byou saved?\b|\bsavings\b")
# Total lines; the strong ones name the amount actually due
_STRONG_TOTAL = re.compile(
    r"^\W*(?:zu zahlen(?:der betrag)?|zahlbetrag|rechnungsbetrag|gesamtbetrag|gesamtsumme|endbetrag|"
    r"amount due|total due|balance due|grand total)\b"
)
_WEAK_TOTAL = re.compile(r"^\W*(?:summe|gesamt|total)\b")

_DATE = re.compile(r"(?<![\d.])(?:(\d{1,2})\.(\d{1,2})\.(\d{4})|(\d{4})-(\d{2})-(\d{2}))(?![\d])")
_DATE_LABELS = (
    re.compile(r"rechnungsdatum|belegdatum|kaufdatum|invoice date|receipt date"),
    re.compile(r"\bdatum\b|\bdate\b"),
)
_NOT_A_MERCHANT = re.compile(r"^(?:rechnung|invoice|kundenbeleg|quittung|beleg|receipt|seite|page|datum|date)\b")


# Mistakes of text recognition, repaired only where the result can be nothing but an amount
_SPACED_AMOUNT = re.compile(
    r"(?<![\d.,])(\d{1,6})(?: {1,2}([.,]) {0,2}|([.,]) {1,2})(\d{2})(?= ?(?:€|EUR|[A-D]\b|\*|-(?![\w]))| ?$)"
)
_MISREAD_AMOUNT = re.compile(r"(-?)([\dOolI]{1,10}[.,][\dOolI]{2})((?:-|€|EUR)?[A-D]?\*?)")
_DIGITS = str.maketrans("OolI", "0011")
_GLUED_STAR = re.compile(r" ([A-D])\*$")
_GLUED_TIME = re.compile(r"(?<![\d.])(\d{1,2}\.\d{1,2}\.20\d{2})(?=\d{1,2}:\d{2})")


def _repair(line: str) -> str:
    """ "1, 99" and "12 ,99" become "1,99"; "O", "l" and "I" inside an amount become digits."""
    line = _SPACED_AMOUNT.sub(lambda m: f"{m[1]}{m[2] or m[3]}{m[4]}", line)
    line = _GLUED_STAR.sub(r" \1 *", line)  # tax letter and "*" read as one word
    line = _GLUED_TIME.sub(r"\1 ", line)  # date and time read as one word
    words = []
    for word in line.split(" "):
        m = _MISREAD_AMOUNT.fullmatch(word)
        # At least one real digit, otherwise it is a word
        if m and any(c.isdigit() for c in m[2]):
            word = m[1] + m[2].translate(_DIGITS) + m[3]
        words.append(word)
    return " ".join(words)


@dataclass
class ParsedItem:
    name: str
    amount: Decimal
    quantity: Decimal | None = None


@dataclass
class ParsedReceipt:
    merchant: str | None = None
    date: date | None = None
    total: Decimal | None = None
    items: list[ParsedItem] = field(default_factory=list)


def _amount(token: str) -> tuple[Decimal, str | None] | None:
    """Value and attached tax letter of an amount token."""
    if len(token) > MAX_TOKEN_LENGTH:
        return None
    m = _AMOUNT.fullmatch(token)
    if m is None:
        return None
    value = Decimal(f"{m['int'].replace('.', '').replace(',', '')}.{m['dec']}")
    if value >= AMOUNT_LIMIT:
        return None
    if m["sign"] or m["sign2"] or m["trail"]:
        value = -value
    return value, m["letter"]


def _trailing_amount(tokens: list[str]) -> tuple[Decimal, int] | None:
    """The amount a line ends with (ignoring currency, tax letter and "*") and its token position."""
    for i in range(len(tokens) - 1, max(len(tokens) - 5, -1), -1):
        found = _amount(tokens[i])
        if found is not None:
            value = found[0]
            # A minus sign separated by a space, before or after the amount
            if (i and tokens[i - 1] == "-") or tokens[i + 1 : i + 2] == ["-"]:
                value = -abs(value)
            return value, i
        if not (tokens[i].upper() in _CURRENCY or tokens[i] in _TAX_LETTERS or tokens[i] in ("*", "-")):
            return None
    return None


def _segments(tokens: list[str]) -> list[list[str]]:
    """Splits a line that carries several items, each ending with amount and tax letter."""
    ends: list[int] = []
    i = 0
    while i < len(tokens):
        found = _amount(tokens[i])
        if found is not None:
            end = i if found[1] else None
            if end is None and i + 1 < len(tokens) and tokens[i + 1] in _TAX_LETTERS:
                end = i + 1
            if end is not None:
                if end + 1 < len(tokens) and tokens[end + 1] == "*":
                    end += 1
                ends.append(end + 1)
                i = end
        i += 1
    if len(ends) < 2:
        return [tokens]
    segments = [tokens[start:end] for start, end in zip([0, *ends[:-1]], ends, strict=True)]
    # Every part needs a name of its own, otherwise the amounts are columns of one item
    if not all(any(_amount(t) is None and _has_letters(t, 2) for t in s) for s in segments):
        return [tokens]
    if rest := tokens[ends[-1] :]:
        segments.append(rest)
    return segments


def _has_letters(text: str, count: int = 1) -> bool:
    return sum(c.isalpha() for c in text) >= count


def _item(tokens: list[str], amount_at: int, amount: Decimal) -> ParsedItem | None:
    """Name and quantity from the tokens before the amount (which may hold more columns)."""
    name = tokens[:amount_at]
    quantity: Decimal | None = None
    columns = 0
    while name:
        token = name[-1]
        if _amount(token) is not None:
            columns += 1
        elif columns and token.isdecimal() and len(token) <= 4:
            quantity = Decimal(token) if int(token) else None
        elif token.endswith("%"):
            # A tax rate column is dropped; "Milch 3,5%" belongs to the name
            before = name[-2] if len(name) > 1 else ""
            if not (columns or before.isdecimal() or _amount(before) is not None):
                break
        elif not (token.upper() in _CURRENCY or token.lower() in _UNITS or token in ("-",)):
            break
        name.pop()
    # Position number of an invoice table row
    if columns and len(name) > 1 and name[0].rstrip(".").isdigit():
        name = name[1:]
    text = " ".join(name)
    if m := _LEADING_QUANTITY.fullmatch(text):
        quantity, text = Decimal(m["qty"]), m["name"]
    text = text.strip(" :.*")
    if not _has_letters(text):
        return None
    return ParsedItem(name=text[:MAX_NAME_LENGTH], amount=amount, quantity=quantity)


def _find_date(lines: list[str]) -> date | None:
    best: tuple[int, date] | None = None
    for line in lines:
        for m in _DATE.finditer(line):
            d, mon, y, iso_y, iso_m, iso_d = m.groups()
            try:
                found = date(int(y or iso_y), int(mon or iso_m), int(d or iso_d))
            except ValueError:
                continue
            lower = line.casefold()
            rank = next((i for i, label in enumerate(_DATE_LABELS) if label.search(lower)), len(_DATE_LABELS))
            if best is None or rank < best[0]:
                best = rank, found
    return best[1] if best else None


def _find_merchant(lines: list[str]) -> str | None:
    for line in lines[:15]:
        if (
            _has_letters(line, 3)
            and not _NOT_A_MERCHANT.search(line.casefold())
            and not _DATE.search(line)
            and not any(_amount(t) for t in line.split())
        ):
            return line.strip(" *=-")[:MAX_MERCHANT_LENGTH] or None
    return None


def parse(text: str, *, ocr: bool = False) -> ParsedReceipt:
    """`ocr` repairs typical mistakes of text recognition; never set it for a PDF's text layer."""
    lines = [" ".join(raw.split()) for raw in text.splitlines()]
    lines = [line for line in lines if line and len(line) <= MAX_LINE_LENGTH]
    if ocr:
        lines = [_repair(line) for line in lines]
    result = ParsedReceipt(merchant=_find_merchant(lines), date=_find_date(lines))

    strong: Decimal | None = None
    weak: Decimal | None = None
    # Items come before the first total; what follows are payment and tax details
    items_done = False
    previous: ParsedItem | None = None
    for line in lines:
        lower = line.casefold()
        tokens = line.split()
        if _SUBTOTAL.search(lower):
            previous = None
            continue
        is_strong = _STRONG_TOTAL.search(lower) is not None
        if is_strong or _WEAK_TOTAL.search(lower):
            found = _trailing_amount(tokens)
            # "Summe MwSt 1,23" is a tax amount, "Gesamtbetrag inkl. MwSt" the total
            if found and (is_strong or not _TAX.search(lower)):
                items_done = True
                if is_strong:
                    strong = found[0]
                elif weak is None:
                    weak = found[0]
            continue
        if items_done:
            continue
        if m := _QUANTITY_LINE.fullmatch(line):
            if previous is not None:
                previous.quantity = Decimal(m["qty"].replace(",", "."))
            continue
        if _TAX.search(lower) or _PAYMENT.search(lower) or _POINTS.search(lower):
            previous = None
            continue
        for segment in _segments(tokens):
            found = _trailing_amount(segment)
            if found is None:
                continue
            item = _item(segment, found[1], found[0])
            if item is not None and len(result.items) < MAX_ITEMS:
                result.items.append(item)
                previous = item
    result.total = strong if strong is not None else weak
    return result
