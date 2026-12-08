"""Links bank transactions to imported merchant orders.

1. **Order number** (sure link): the order number (`123-1234567-1234567`)
   appears in the purpose or payee. Banks wrap long purposes, so the purpose is
   also searched with all whitespace removed.
2. **Amount** (suggestion): a debit equals an order total (or the subtotal of
   one shipment) to the cent and is booked shortly after the order date. The
   user confirms or rejects these suggestions.

Rejected links are kept so that a pair is never suggested again. Manual and
confirmed links are never touched, and categories are not changed here.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from datetime import timedelta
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

ORDER_NUMBER = re.compile(r"(?<!\d)\d{3}-\d{7}-\d{7}(?!\d)")
DAYS_BEFORE = 2  # booked before the order date (time zones, pre-authorization)
DAYS_AFTER = 30  # billing happens at shipment, which can take a while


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


def _candidate_amounts(order: MerchantOrder) -> set[Decimal]:
    """Total and, for orders shipped in several parts, the subtotal of each shipment."""
    amounts = {order.total.quantize(Decimal("0.01"))}
    shipments: dict[object, Decimal] = defaultdict(Decimal)
    for item in order.items:
        if item.ship_date is not None and item.amount is not None:
            shipments[item.ship_date] += item.amount
    if len(shipments) >= 2:
        amounts |= {s.quantize(Decimal("0.01")) for s in shipments.values() if s > 0}
    return amounts


def match(db: Session, household_id: int, transactions: Sequence[Transaction] | None = None) -> tuple[int, int]:
    """Creates links; returns (confirmed, suggested) counts of links created or upgraded. Flushes, never commits."""
    merchants = db.scalars(select(MerchantAccount).where(MerchantAccount.household_id == household_id)).all()
    if not merchants:
        return 0, 0
    if transactions is None:
        transactions = db.scalars(
            select(Transaction).where(
                Transaction.account_id.in_(select(Account.id).where(Account.household_id == household_id))
            )
        ).all()
    if not transactions:
        return 0, 0

    confirmed_count = suggested_count = 0
    for merchant in merchants:
        pattern = compile_pattern(merchant.match_pattern)
        candidates = [t for t in transactions if pattern.search(f"{t.payee or ''} {t.purpose or ''}")]
        if not candidates:
            continue
        c, s = _match_merchant(db, merchant, candidates)
        confirmed_count += c
        suggested_count += s
    return confirmed_count, suggested_count


def _match_merchant(db: Session, merchant: MerchantAccount, candidates: list[Transaction]) -> tuple[int, int]:
    orders = db.scalars(
        select(MerchantOrder)
        .where(MerchantOrder.merchant_account_id == merchant.id)
        .options(selectinload(MerchantOrder.items))
    ).all()
    if not orders:
        return 0, 0
    by_number = {o.order_number: o for o in orders}
    order_ids = [o.id for o in orders]
    tx_ids = {t.id for t in candidates}
    links: dict[tuple[int, int], TransactionOrderLink] = {
        (link.transaction_id, link.order_id): link
        for link in db.scalars(select(TransactionOrderLink).where(TransactionOrderLink.order_id.in_(order_ids)))
        if link.transaction_id in tx_ids
    }

    confirmed = suggested = 0
    # 1. order number
    for t in candidates:
        for number in order_numbers_in(t):
            order = by_number.get(number)
            if order is None:
                continue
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
                confirmed += 1
            elif link.status == OrderLinkStatus.suggested:
                link.method, link.status = OrderLinkMethod.order_number, OrderLinkStatus.confirmed
                confirmed += 1
    db.flush()

    # 2. amount and date
    linked_tx = {tid for (tid, _), link in links.items() if link.status != OrderLinkStatus.rejected}
    debits = [t for t in candidates if t.amount < 0 and t.id not in linked_tx]
    if not debits:
        return confirmed, suggested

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
        if "cancel" in (order.status or "").lower() or paid[order.id] >= order.total > 0:
            continue
        for amount in _candidate_amounts(order):
            by_amount[amount].append(order)

    for t in debits:
        fits = []
        for order in by_amount.get(-t.amount.quantize(Decimal("0.01")), []):
            if (t.id, order.id) in links:  # rejected (others cannot exist here)
                continue
            if (
                order.order_date - timedelta(days=DAYS_BEFORE)
                <= t.booking_date
                <= order.order_date + timedelta(days=DAYS_AFTER)
            ):
                fits.append((abs((t.booking_date - order.order_date).days), order))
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
        suggested += 1
    db.flush()
    return confirmed, suggested
