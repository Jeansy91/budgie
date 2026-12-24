"""What differs between the merchant kinds (Amazon, PayPal).

One `MerchantKind` per kind in `KINDS`: defaults for a new merchant account, the export parser and the clues the
matching uses. The algorithm shared by all kinds is in `matching.py`.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import BinaryIO

from ..models import MerchantOrder, Transaction
from . import amazon, paypal
from .common import ParsedExport

CENT = Decimal("0.01")
ORDER_NUMBER = re.compile(r"(?<!\d)\d{3}-\d{7}-\d{7}(?!\d)")
MIN_REFERENCE = 10  # shorter bank references and transaction codes are too unspecific
# Funding sources that never debit the bank account in the payment's amount
NOT_FROM_BANK = ("guthaben", "balance", "karte", "card", "visa", "mastercard", "amex")

# Orders that a transaction surely belongs to
SureOrders = Callable[[Transaction], list[MerchantOrder]]


@dataclass(frozen=True)
class MerchantKind:
    default_name: str
    default_pattern: str
    parse_export: Callable[[bytes | BinaryIO], ParsedExport]
    # Booking window around the order date: (days before, days after)
    booking_window: tuple[int, int]
    # An order with one of these words in its status was never charged
    skipped_status: tuple[str, ...]
    # Indexes the merchant's orders for finding those named in a transaction's text
    sure_orders: Callable[[Sequence[MerchantOrder]], SureOrders]
    # Debit amounts a charged order can appear as at the bank
    debit_amounts: Callable[[MerchantOrder], set[Decimal]]
    # Whether the counterparty name in the bank text decides between orders of the same amount
    counterparty_breaks_ties: bool


# --- Amazon ---------------------------------------------------------------


def order_numbers_in(transaction: Transaction) -> list[str]:
    """Order numbers in payee and purpose, including purposes wrapped across lines."""
    found: dict[str, None] = {}
    purpose = transaction.purpose or ""
    for text in (purpose, transaction.payee or "", re.sub(r"\s+", "", purpose)):
        for m in ORDER_NUMBER.finditer(text):
            found[m.group(0)] = None
    return list(found)


def _by_order_number(orders: Sequence[MerchantOrder]) -> SureOrders:
    by_number = {o.order_number: o for o in orders}
    return lambda t: [by_number[n] for n in order_numbers_in(t) if n in by_number]


def _shipment_amounts(order: MerchantOrder) -> set[Decimal]:
    """Total and, for orders shipped in several parts, the subtotal of each shipment."""
    amounts = {order.total.quantize(CENT)}
    shipments: dict[object, Decimal] = defaultdict(Decimal)
    for item in order.items:
        if item.ship_date is not None and item.amount is not None:
            shipments[item.ship_date] += item.amount
    if len(shipments) >= 2:
        amounts |= {s.quantize(CENT) for s in shipments.values() if s > 0}
    return amounts


# --- PayPal ---------------------------------------------------------------


def paypal_orders_in(
    transaction: Transaction, by_number: dict[str, MerchantOrder], by_reference: dict[str, list[MerchantOrder]]
) -> list[MerchantOrder]:
    """Orders whose bank reference or transaction code appears in payee or purpose (also in wrapped purposes)."""
    purpose = (transaction.purpose or "").casefold()
    payee = (transaction.payee or "").casefold()
    texts = (purpose, payee, re.sub(r"\s+", "", purpose + payee))
    found: dict[int, MerchantOrder] = {}
    for key, orders in [*by_reference.items(), *((n, [o]) for n, o in by_number.items())]:
        if len(orders) == 1 and any(key.casefold() in text for text in texts):  # a shared reference is ambiguous
            found[orders[0].id] = orders[0]
    return list(found.values())


def _by_reference_or_code(orders: Sequence[MerchantOrder]) -> SureOrders:
    by_number = {o.order_number: o for o in orders if len(o.order_number) >= MIN_REFERENCE}
    by_reference: dict[str, list[MerchantOrder]] = defaultdict(list)
    for o in orders:
        if o.bank_reference and len(o.bank_reference) >= MIN_REFERENCE:
            by_reference[o.bank_reference].append(o)
    return lambda t: paypal_orders_in(t, by_number, by_reference)


def _amount_from_bank(order: MerchantOrder) -> set[Decimal]:
    """The total, if the payment is in EUR and funded from the bank account."""
    method = (order.payment_method or "").casefold()
    if order.currency != "EUR" or any(word in method for word in NOT_FROM_BANK):
        return set()
    return {order.total.quantize(CENT)}


KINDS: dict[str, MerchantKind] = {
    # Booked before the order date (time zones, pre-authorization); billing happens at shipment (can take a while)
    "amazon": MerchantKind(
        default_name="Amazon",
        default_pattern="amazon|amzn",
        parse_export=amazon.parse_export,
        booking_window=(2, 30),
        skipped_status=("cancel",),
        sure_orders=_by_order_number,
        debit_amounts=_shipment_amounts,
        counterparty_breaks_ties=False,
    ),
    # Direct debits follow the payment within days
    "paypal": MerchantKind(
        default_name="PayPal",
        default_pattern="paypal",
        parse_export=paypal.parse_export,
        booking_window=(1, 10),
        skipped_status=(
            *("cancel", "storniert", "denied", "abgelehnt", "reversed", "rueckgebucht", "failed", "fehlgeschlagen"),
            *("expired", "abgelaufen", "voided", "refused"),
        ),
        sure_orders=_by_reference_or_code,
        debit_amounts=_amount_from_bank,
        counterparty_breaks_ties=True,
    ),
}


def merchant_kind(kind: str) -> MerchantKind:
    """The description of a stored kind; unknown ones are treated like Amazon."""
    return KINDS.get(kind, KINDS["amazon"])
