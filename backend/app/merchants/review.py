"""Review lists after an import: open suggestions and orders that still have no booking.

Reuses the rules of the automatic matching (`matching.py`): which orders can be charged to the bank account,
the booking window per merchant kind and the merchant's match pattern. Read-only; nothing is flushed here.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import (
    Account,
    MerchantAccount,
    MerchantOrder,
    OrderLinkStatus,
    Transaction,
    TransactionOrderLink,
)
from ..text import like_pattern
from .kinds import CENT
from .matching import booking_window, chargeable_amounts, compile_pattern, in_booking_window

MAX_OPEN_ORDERS = 200
MAX_CANDIDATES = 8  # per order, closest booking date first

TransactionRow = tuple[Transaction, str]  # the transaction and the name of its account


@dataclass
class OpenOrder:
    order: MerchantOrder
    candidates: list[TransactionRow] = field(default_factory=list)


def suggested_links(
    db: Session, merchant_id: int, account_ids: Any
) -> list[tuple[TransactionOrderLink, TransactionRow]]:
    """Suggested links of the merchant's orders, newest booking first."""
    rows = db.execute(
        select(TransactionOrderLink, Transaction, Account.name)
        .join(Transaction, Transaction.id == TransactionOrderLink.transaction_id)
        .join(Account, Account.id == Transaction.account_id)
        .join(MerchantOrder, MerchantOrder.id == TransactionOrderLink.order_id)
        .where(
            MerchantOrder.merchant_account_id == merchant_id,
            TransactionOrderLink.status == OrderLinkStatus.suggested,
            Transaction.account_id.in_(account_ids),
        )
        .options(
            selectinload(TransactionOrderLink.order).selectinload(MerchantOrder.items),
            selectinload(TransactionOrderLink.order).selectinload(MerchantOrder.merchant),
        )
        .order_by(Transaction.booking_date.desc(), TransactionOrderLink.id.desc())
    ).all()
    return [(link, (t, account)) for link, t, account in rows]


def conflicting_link_ids(rows: list[tuple[TransactionOrderLink, TransactionRow]]) -> set[int]:
    """Suggestions that must be checked one by one.

    A transaction with several suggestions, or an order with several suggestions of the same amount (the same
    payment cannot be booked twice; different amounts are legitimate shipment splits).
    """
    per_tx: dict[int, int] = defaultdict(int)
    per_order_amount: dict[tuple[int, Decimal], int] = defaultdict(int)
    for link, (t, _) in rows:
        per_tx[t.id] += 1
        per_order_amount[(link.order_id, t.amount.quantize(CENT))] += 1
    return {
        link.id
        for link, (t, _) in rows
        if per_tx[t.id] > 1 or per_order_amount[(link.order_id, t.amount.quantize(CENT))] > 1
    }


def open_orders(db: Session, merchant: MerchantAccount, account_ids: Any) -> tuple[list[OpenOrder], int]:
    """Orders without a confirmed or suggested link that were charged to the bank, with candidate transactions.

    Only orders inside the period covered by the household's transactions are listed. Orders with candidates
    come first, then the newest orders. Returns the capped list and the total number.
    """
    first, last = db.execute(
        select(func.min(Transaction.booking_date), func.max(Transaction.booking_date)).where(
            Transaction.account_id.in_(account_ids)
        )
    ).one()
    if first is None or last is None:
        return [], 0

    active = TransactionOrderLink.status.in_([OrderLinkStatus.confirmed, OrderLinkStatus.suggested])
    orders = db.scalars(
        select(MerchantOrder)
        .where(
            MerchantOrder.merchant_account_id == merchant.id,
            MerchantOrder.order_date.between(first, last),
            ~exists().where(TransactionOrderLink.order_id == MerchantOrder.id, active),
        )
        .options(selectinload(MerchantOrder.items), selectinload(MerchantOrder.merchant))
    ).all()
    amounts = {o.id: chargeable_amounts(o, merchant.kind) for o in orders}
    orders = [o for o in orders if amounts[o.id]]
    if not orders:
        return [], 0

    days_before, days_after = booking_window(merchant.kind)
    wanted = {-a for o in orders for a in amounts[o.id]}
    rows = db.execute(
        select(Transaction, Account.name)
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Transaction.account_id.in_(account_ids),
            Transaction.amount.in_(wanted),
            Transaction.booking_date.between(
                min(o.order_date for o in orders) - timedelta(days=days_before),
                max(o.order_date for o in orders) + timedelta(days=days_after),
            ),
            ~exists().where(TransactionOrderLink.transaction_id == Transaction.id, active),
        )
    ).all()
    pattern = compile_pattern(merchant.match_pattern)
    by_amount: dict[Decimal, list[TransactionRow]] = defaultdict(list)
    for t, account in rows:
        if pattern.search(f"{t.payee or ''} {t.purpose or ''}"):
            by_amount[-t.amount.quantize(CENT)].append((t, account))
    rejected = set(
        db.execute(
            select(TransactionOrderLink.transaction_id, TransactionOrderLink.order_id).where(
                TransactionOrderLink.order_id.in_([o.id for o in orders]),
                TransactionOrderLink.status == OrderLinkStatus.rejected,
            )
        )
    )

    result = []
    for order in orders:
        found: dict[int, TransactionRow] = {}
        for amount in amounts[order.id]:
            for t, account in by_amount.get(amount, []):
                in_window = in_booking_window(t.booking_date, order.order_date, merchant.kind)
                if (t.id, order.id) not in rejected and in_window:
                    found[t.id] = (t, account)
        nearest = sorted(found.values(), key=lambda r: (abs((r[0].booking_date - order.order_date).days), r[0].id))
        result.append(OpenOrder(order, nearest[:MAX_CANDIDATES]))
    result.sort(key=lambda o: (not o.candidates, -o.order.order_date.toordinal(), -o.order.id))
    return result[:MAX_OPEN_ORDERS], len(result)


def search_transactions(
    db: Session, order: MerchantOrder, account_ids: Any, q: str | None, limit: int
) -> list[TransactionRow]:
    """Debits to link by hand. Without a text: the same amount, closest to the order date first."""
    query = (
        select(Transaction, Account.name)
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.account_id.in_(account_ids), Transaction.amount < 0)
    )
    if q and q.strip():
        like = like_pattern(q)
        rows = db.execute(
            query.where(
                or_(Transaction.payee.ilike(like), Transaction.purpose.ilike(like), Transaction.custom_name.ilike(like))
            )
            .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
            .limit(limit)
        ).all()
        return [(t, account) for t, account in rows]
    wanted = {-a for a in chargeable_amounts(order, order.merchant.kind)} or {-order.total.quantize(CENT)}
    rows = db.execute(query.where(Transaction.amount.in_(wanted)).limit(500)).all()
    rows = sorted(rows, key=lambda r: (abs((r[0].booking_date - order.order_date).days), r[0].id))
    return [(t, account) for t, account in rows[:limit]]
