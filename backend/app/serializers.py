"""Builds API response models that need more than the database row itself. Shared by several routers."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .ai import service as ai
from .deps import DB
from .models import OrderLinkStatus, Rule, Transaction, TransactionOrderLink
from .receipts.service import receipt_counts
from .schemas import RuleOut, TransactionOut


def rule_out(db: DB, rule: Rule) -> RuleOut:
    out = RuleOut.model_validate(rule)
    out.match_count = db.scalar(select(func.count(Transaction.id)).where(Transaction.rule_id == rule.id)) or 0
    return out


def order_links(db: Session, transaction_ids: list[int]) -> dict[int, str]:
    """ "confirmed" or "suggested" per transaction that has a merchant order link (one aggregated query)."""
    if not transaction_ids:
        return {}
    rows = db.execute(
        select(
            TransactionOrderLink.transaction_id,
            func.bool_or(TransactionOrderLink.status == OrderLinkStatus.confirmed),
        )
        .where(
            TransactionOrderLink.transaction_id.in_(transaction_ids),
            TransactionOrderLink.status != OrderLinkStatus.rejected,
        )
        .group_by(TransactionOrderLink.transaction_id)
    )
    return {tid: "confirmed" if confirmed else "suggested" for tid, confirmed in rows}


def attach_links(db: Session, out: list[TransactionOut]) -> None:
    """Sets order_link, linked_merchant (the real merchant behind PayPal) and receipt_count, in three queries."""
    links = order_links(db, [o.id for o in out])
    confirmed = [tid for tid, state in links.items() if state == "confirmed"]
    merchants = ai.counterparties(db, confirmed) if confirmed else {}
    receipts = receipt_counts(db, [o.id for o in out])
    for o in out:
        o.receipt_count = receipts.get(o.id, 0)
        o.order_link = links.get(o.id)  # type: ignore[assignment]
        o.linked_merchant = merchants.get(o.id)


def transaction_out(db: Session, t: Transaction) -> TransactionOut:
    out = TransactionOut.model_validate(t)
    attach_links(db, [out])
    return out
