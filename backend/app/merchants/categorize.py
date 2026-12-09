"""Re-categorization of transactions whose real merchant became known through a confirmed PayPal link."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import service as ai
from ..config import get_settings
from ..models import CategorySource, Transaction


def categorize_linked(db: Session, household_id: int, transaction_ids: Collection[int]) -> None:
    """Lets the AI look again at transactions that now have a confirmed merchant (PayPal).

    Manual and rule assignments stay untouched; AI results are recomputed with the merchant instead of
    "PayPal" as payee. Transactions without such a merchant (Amazon) are skipped. Does not commit.
    """
    known = ai.counterparties(db, transaction_ids)
    if not known:
        return
    rows = db.scalars(select(Transaction).where(Transaction.id.in_(known))).all()
    result = ai.categorize(db, household_id, rows, redo_model=True)
    if get_settings().ai_enabled and any(
        t.category_source in (CategorySource.manual, CategorySource.rule) for t in rows
    ):
        # Their text changed in the training data as well
        ai.after_commit(db, lambda: ai.schedule_retrain(household_id))
    if result.unsure_ids:
        ids = result.unsure_ids
        ai.after_commit(db, lambda: ai.schedule_llm(household_id, ids))
