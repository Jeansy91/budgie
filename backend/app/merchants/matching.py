"""Links bank transactions to imported merchant orders.

1. **Order number** (sure link): the order number (`123-1234567-1234567`)
   appears in the purpose or payee. Banks wrap long purposes, so the purpose is
   also searched with all whitespace removed.
2. **Amount** (suggestion): a debit equals an order total (or the subtotal of
   one shipment) to the cent and is booked shortly after the order date. The
   user confirms or rejects these suggestions.

PayPal payments are matched the same way, with other clues. The sure link is
the bank reference (or the transaction code) in the purpose; the suggestion
needs the amount and a booking within a few days, and the merchant name in the
purpose breaks ties. Payments funded from the PayPal balance or by card never
reach the bank account in that amount and are skipped.

Rejected links are kept so that a pair is never suggested again. Manual and
confirmed links are never touched, and categories are not changed here.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..models import (
    Account,
    MerchantAccount,
    MerchantOrder,
    OrderLinkMethod,
    OrderLinkStatus,
    Transaction,
    TransactionOrderLink,
)
from ..text import UMLAUTS

ORDER_NUMBER = re.compile(r"(?<!\d)\d{3}-\d{7}-\d{7}(?!\d)")
# Booking window around the order date per merchant kind: (days before, days after)
# Amazon: booked before the order date (time zones, pre-authorization); billing happens at shipment (can take a while)
# PayPal: direct debits follow the payment within days
WINDOWS = {"amazon": (2, 30), "paypal": (1, 10)}
# An order with one of these words in its status was never charged
SKIPPED_STATUS = {
    "amazon": ("cancel",),
    "paypal": (
        *("cancel", "storniert", "denied", "abgelehnt", "reversed", "rueckgebucht", "failed", "fehlgeschlagen"),
        *("expired", "abgelaufen", "voided", "refused"),
    ),
}
CENT = Decimal("0.01")
MIN_REFERENCE = 10  # shorter bank references and transaction codes are too unspecific
# Funding sources that never debit the bank account in the payment's amount
NOT_FROM_BANK = ("guthaben", "balance", "karte", "card", "visa", "mastercard", "amex")
GENERIC_NAME_WORDS = {"gmbh", "shop", "store", "online", "europe", "paypal", "limited", "corp", "www", "com"}


def compile_pattern(pattern: str) -> re.Pattern[str]:
    """Case-insensitive regex; an invalid one is treated as a plain substring."""
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error:
        return re.compile(re.escape(pattern), re.IGNORECASE)


def order_numbers_in(transaction: Transaction) -> list[str]:
    """Order numbers in payee and purpose, including purposes wrapped across lines."""
    found: dict[str, None] = {}
    purpose = transaction.purpose or ""
    for text in (purpose, transaction.payee or "", re.sub(r"\s+", "", purpose)):
        for m in ORDER_NUMBER.finditer(text):
            found[m.group(0)] = None
    return list(found)


def _normalized(text: str) -> str:
    """Lowercase words only, umlauts spelled out: for comparing merchant names with bank texts."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.casefold().translate(UMLAUTS)).split())


def counterparty_in(counterparty: str | None, text: str) -> bool:
    """Whether a distinctive word (4+ letters) of the merchant name appears in the normalized bank text."""
    words = {w for w in _normalized(counterparty or "").split() if len(w) >= 4 and w not in GENERIC_NAME_WORDS}
    return any(w in text for w in words)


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


def _candidate_amounts(order: MerchantOrder) -> set[Decimal]:
    """Total and, for orders shipped in several parts, the subtotal of each shipment."""
    amounts = {order.total.quantize(CENT)}
    shipments: dict[object, Decimal] = defaultdict(Decimal)
    for item in order.items:
        if item.ship_date is not None and item.amount is not None:
            shipments[item.ship_date] += item.amount
    if len(shipments) >= 2:
        amounts |= {s.quantize(CENT) for s in shipments.values() if s > 0}
    return amounts


def booking_window(kind: str) -> tuple[int, int]:
    """Days before and after the order date in which a charge is booked."""
    return WINDOWS.get(kind, WINDOWS["amazon"])


def in_booking_window(booked: date, order_date: date, kind: str) -> bool:
    """Whether a charge booked on that day can belong to an order of that date."""
    days_before, days_after = booking_window(kind)
    return order_date - timedelta(days=days_before) <= booked <= order_date + timedelta(days=days_after)


def chargeable_amounts(order: MerchantOrder, kind: str) -> set[Decimal]:
    """Debit amounts the order can appear as at the bank. Empty if it was never charged to the bank account.

    Cancelled orders are skipped; PayPal payments also when they are not in EUR or not funded from the bank.
    """
    status = _normalized(order.status or "")
    if any(word in status for word in SKIPPED_STATUS.get(kind, SKIPPED_STATUS["amazon"])):
        return set()
    if kind == "paypal":
        method = (order.payment_method or "").casefold()
        if order.currency != "EUR" or any(word in method for word in NOT_FROM_BANK):
            return set()
        return {order.total.quantize(CENT)}
    return _candidate_amounts(order)


@dataclass
class MatchResult:
    confirmed: int = 0  # links created or upgraded to confirmed
    suggested: int = 0
    confirmed_transaction_ids: set[int] = field(default_factory=set)


def match(db: Session, household_id: int, transactions: Sequence[Transaction] | None = None) -> MatchResult:
    """Creates links. Flushes, never commits."""
    result = MatchResult()
    merchants = db.scalars(select(MerchantAccount).where(MerchantAccount.household_id == household_id)).all()
    if not merchants:
        return result
    if transactions is None:
        transactions = db.scalars(
            select(Transaction).where(
                Transaction.account_id.in_(select(Account.id).where(Account.household_id == household_id))
            )
        ).all()
    if not transactions:
        return result

    for merchant in merchants:
        pattern = compile_pattern(merchant.match_pattern)
        candidates = [t for t in transactions if pattern.search(f"{t.payee or ''} {t.purpose or ''}")]
        if not candidates:
            continue
        _match_merchant(db, merchant, candidates, result)
    return result


def _match_merchant(db: Session, merchant: MerchantAccount, candidates: list[Transaction], result: MatchResult) -> None:
    paypal = merchant.kind == "paypal"
    orders = db.scalars(
        select(MerchantOrder)
        .where(MerchantOrder.merchant_account_id == merchant.id)
        .options(selectinload(MerchantOrder.items))
    ).all()
    if not orders:
        return
    by_number = {o.order_number: o for o in orders}
    by_reference: dict[str, list[MerchantOrder]] = defaultdict(list)
    for o in orders:
        if o.bank_reference and len(o.bank_reference) >= MIN_REFERENCE:
            by_reference[o.bank_reference].append(o)
    if paypal:
        by_number = {n: o for n, o in by_number.items() if len(n) >= MIN_REFERENCE}
    order_ids = [o.id for o in orders]
    tx_ids = {t.id for t in candidates}
    links: dict[tuple[int, int], TransactionOrderLink] = {
        (link.transaction_id, link.order_id): link
        for link in db.scalars(select(TransactionOrderLink).where(TransactionOrderLink.order_id.in_(order_ids)))
        if link.transaction_id in tx_ids
    }

    # 1. order number (PayPal: bank reference or transaction code)
    for t in candidates:
        if paypal:
            sure = paypal_orders_in(t, by_number, by_reference)
        else:
            sure = [by_number[n] for n in order_numbers_in(t) if n in by_number]
        for order in sure:
            link = links.get((t.id, order.id))
            if link is None:
                link = TransactionOrderLink(
                    transaction_id=t.id,
                    order_id=order.id,
                    method=OrderLinkMethod.order_number,
                    status=OrderLinkStatus.confirmed,
                )
                db.add(link)
                links[(t.id, order.id)] = link
            elif link.status == OrderLinkStatus.suggested:
                link.method, link.status = OrderLinkMethod.order_number, OrderLinkStatus.confirmed
            else:
                continue
            result.confirmed += 1
            result.confirmed_transaction_ids.add(t.id)
    db.flush()

    # 2. amount and date
    linked_tx = {tid for (tid, _), link in links.items() if link.status != OrderLinkStatus.rejected}
    debits = [t for t in candidates if t.amount < 0 and t.id not in linked_tx]
    if not debits:
        return

    paid: dict[int, Decimal] = defaultdict(Decimal)  # per order: sum of confirmed debits
    for order_id, amount in db.execute(
        select(TransactionOrderLink.order_id, func.sum(-Transaction.amount))
        .join(Transaction, Transaction.id == TransactionOrderLink.transaction_id)
        .where(
            TransactionOrderLink.order_id.in_(order_ids),
            TransactionOrderLink.status == OrderLinkStatus.confirmed,
            Transaction.amount < 0,
        )
        .group_by(TransactionOrderLink.order_id)
    ):
        paid[order_id] = amount

    by_amount: dict[Decimal, list[MerchantOrder]] = defaultdict(list)
    for order in orders:
        if paid[order.id] >= order.total > 0:
            continue
        for amount in chargeable_amounts(order, merchant.kind):
            by_amount[amount].append(order)

    for t in debits:
        fits = []
        for order in by_amount.get(-t.amount.quantize(CENT), []):
            if (t.id, order.id) in links:  # rejected (others cannot exist here)
                continue
            if in_booking_window(t.booking_date, order.order_date, merchant.kind):
                fits.append((abs((t.booking_date - order.order_date).days), order))
        if paypal and len(fits) > 1:
            # The merchant name in the bank text decides between payments of the same amount
            text = _normalized(f"{t.payee or ''} {t.purpose or ''}")
            named = [f for f in fits if counterparty_in(f[1].counterparty, text)]
            fits = named or fits
        if not fits:
            continue
        best = min(distance for distance, _ in fits)
        closest = {o.id: o for distance, o in fits if distance == best}
        if len(closest) != 1:
            continue  # ambiguous: better no suggestion than a wrong one
        order = next(iter(closest.values()))
        link = TransactionOrderLink(
            transaction_id=t.id,
            order_id=order.id,
            method=OrderLinkMethod.amount,
            status=OrderLinkStatus.suggested,
        )
        db.add(link)
        links[(t.id, order.id)] = link
        result.suggested += 1
    db.flush()
