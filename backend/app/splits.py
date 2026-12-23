"""Split transactions: one transaction divided into shares with their own categories.

A split transaction has at least two shares whose amounts add up exactly to the
transaction amount. Its `category_source` is `split` and `category_id` holds the
category of the largest share, so it counts as categorized everywhere. Rules,
the AI and transfer detection never touch it, and it is no training data.
Nothing here commits.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from fastapi import status
from sqlalchemy import ColumnElement, exists, select
from sqlalchemy.orm import Session, selectinload

from .ai import service as ai
from .i18n import http_error
from .models import Category, CategorySource, Transaction, TransactionSplit
from .rules import apply_rules
from .transfers import detect_transfers

MAX_SHARES = 100
CENT = Decimal("0.01")
# Numeric(12, 2)
AMOUNT_LIMIT = Decimal("10000000000")


@dataclass
class Share:
    category_id: int
    amount: Decimal
    description: str = ""


def has_share(condition: ColumnElement[bool]) -> ColumnElement[bool]:
    """Condition on a transaction query: one of its shares matches."""
    return exists().where(TransactionSplit.transaction_id == Transaction.id, condition)


def valid_amount(amount: Decimal) -> bool:
    """Fits the database column without rounding."""
    return amount.is_finite() and amount.copy_abs() < AMOUNT_LIMIT and amount == amount.quantize(CENT)


def check_categories(db: Session, household_id: int, category_ids: set[int]) -> None:
    found = set(
        db.scalars(select(Category.id).where(Category.household_id == household_id, Category.id.in_(category_ids)))
    )
    if category_ids - found:
        raise http_error(status.HTTP_404_NOT_FOUND, "categories.not_found")


def validate(t: Transaction, shares: Sequence[Share]) -> None:
    if len(shares) < 2:
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.too_few")
    if len(shares) > MAX_SHARES:
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.too_many", max=MAX_SHARES)
    if any(not valid_amount(s.amount) or s.amount == 0 for s in shares):
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.bad_amount")
    if sum(s.amount for s in shares) != t.amount:
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.sum_mismatch")


def lock(db: Session, t: Transaction) -> None:
    """Serializes concurrent changes of the shares or receipts of one transaction until the commit."""
    db.execute(select(Transaction.id).where(Transaction.id == t.id).with_for_update())
    db.expire(t)


def _reset_assignment(t: Transaction) -> None:
    t.rule_id = None
    t.category_confidence = None
    t.suggested_category_id, t.suggestion_confidence = None, None


def _retrain(db: Session, household_id: int) -> None:
    ai.after_commit(db, lambda: ai.schedule_retrain(household_id))


def _primary(rows: Sequence[TransactionSplit]) -> int | None:
    """Category of the share with the largest absolute amount (ties: the first one)."""
    categorized = [r for r in rows if r.category_id is not None]
    # max() returns the first of equal values
    return max(categorized, key=lambda r: abs(r.amount)).category_id if categorized else None


def set_shares(db: Session, household_id: int, t: Transaction, shares: Sequence[Share]) -> None:
    """Replaces the shares of a transaction. The categories must have been checked."""
    validate(t, shares)
    was_training_data = t.category_source in (CategorySource.manual, CategorySource.rule)
    t.splits = [
        TransactionSplit(position=i, category_id=s.category_id, amount=s.amount, description=s.description)
        for i, s in enumerate(shares)
    ]
    t.category_id, t.category_source = _primary(t.splits), CategorySource.split
    _reset_assignment(t)
    if was_training_data:
        _retrain(db, household_id)


def assign_manual(db: Session, household_id: int, t: Transaction, category_id: int) -> None:
    """Gives the whole transaction one category, chosen by the user."""
    t.splits = []
    t.category_id, t.category_source = category_id, CategorySource.manual
    _reset_assignment(t)
    _retrain(db, household_id)


def clear(db: Session, household_id: int, t: Transaction) -> None:
    """Removes the shares and categorizes the transaction like a fresh import.

    Transactions that are not split stay as they are.
    """
    if t.category_source != CategorySource.split:
        return
    t.splits = []
    t.category_id, t.category_source = None, None
    _reset_assignment(t)
    db.flush()
    detect_transfers(db, household_id, [t])
    apply_rules(db, household_id, [t])
    result = ai.categorize(db, household_id, [t])
    if result.unsure_ids:
        ids = result.unsure_ids
        ai.after_commit(db, lambda: ai.schedule_llm(household_id, ids))


def release_categories(db: Session, category_ids: Sequence[int]) -> None:
    """Repairs split transactions before the categories are deleted.

    Their shares lose the category and the transaction's primary category is
    recomputed. Without any categorized share left, the shares are removed and
    the transaction becomes uncategorized.
    """
    affected = db.scalars(
        select(Transaction)
        .where(
            Transaction.category_source == CategorySource.split,
            has_share(TransactionSplit.category_id.in_(category_ids)),
        )
        .options(selectinload(Transaction.splits))
    ).all()
    for t in affected:
        for share in t.splits:
            if share.category_id in category_ids:
                share.category_id = None
        t.category_id = _primary(t.splits)
        if t.category_id is None:
            t.splits = []
            t.category_source = None
    db.flush()
