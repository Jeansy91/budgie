"""Stores a parsed order or payment export (Amazon, PayPal): upsert by order number, items replaced."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import MerchantAccount, MerchantOrder, MerchantOrderItem
from .common import ParsedExport

CENT = Decimal("0.01")


@dataclass
class StoreResult:
    orders_total: int = 0
    orders_new: int = 0
    orders_updated: int = 0
    items: int = 0
    refunds: int = 0


def _money(value: Decimal | None) -> Decimal | None:
    return None if value is None else value.quantize(CENT)


def store_export(db: Session, merchant: MerchantAccount, parsed: ParsedExport) -> StoreResult:
    """Idempotent: importing the same or a newer export again updates orders and replaces their items."""
    result = StoreResult(orders_total=len(parsed.orders))
    existing = {
        o.order_number: o
        for o in db.scalars(
            select(MerchantOrder)
            .where(MerchantOrder.merchant_account_id == merchant.id)
            .options(selectinload(MerchantOrder.items))
        )
    }
    for p in parsed.orders:
        order = existing.get(p.order_number)
        if order is None:
            order = MerchantOrder(merchant_account_id=merchant.id, order_number=p.order_number)
            db.add(order)
            existing[p.order_number] = order
            result.orders_new += 1
        else:
            result.orders_updated += 1
        order.order_date = p.order_date
        order.total = _money(p.total) or Decimal(0)
        order.currency = p.currency
        order.status = p.status
        order.payment_method = p.payment_method
        order.counterparty = p.counterparty
        order.bank_reference = p.bank_reference
        if p.order_number in parsed.refunds:
            order.refunded = _money(parsed.refunds[p.order_number])
            result.refunds += 1
        order.items = [
            MerchantOrderItem(
                position=i,
                name=item.name,
                asin=item.asin,
                quantity=item.quantity,
                amount=_money(item.amount),
                ship_date=item.ship_date,
            )
            for i, item in enumerate(p.items)
        ]
        result.items += len(p.items)
    merchant.last_import_at = datetime.now(UTC)
    db.flush()
    return result
