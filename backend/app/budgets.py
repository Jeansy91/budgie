"""Monthly budgets per category.

A budget applies from the month `valid_from` until the next entry of the same
category; an entry without an amount ends it. Only categories whose main
category is an expense have budgets. Entries of other categories are kept but
ignored, so changing the kind back restores them.

Spending comes from `reports.month_report`, like the monthly overview. What
counts against a budget is the spending on shared accounts, so every user sees
the same figures. Spending on private accounts is only reported to the users who
can see them. Nothing here commits.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import reports
from .deps import visible_account_ids
from .i18n import category_name
from .models import Account, Budget, Category, CategoryKind, Transaction, User
from .schemas import BudgetOut, BudgetOverviewOut

ZERO = Decimal("0.00")
AVERAGE_MONTHS = 6


def _add_months(month: date, delta: int) -> date:
    index = month.year * 12 + month.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def active(db: Session, household_id: int, month: date) -> dict[int, Decimal]:
    """Budget amount per expense category in the month starting at `month`."""
    rows = db.execute(
        select(Budget.category_id, Budget.amount)
        .join(Category, Category.id == Budget.category_id)
        .where(
            Category.household_id == household_id,
            # Subcategories always have the kind of their main category
            Category.kind == CategoryKind.expense,
            Budget.valid_from <= month,
        )
        .order_by(Budget.valid_from)
    ).all()
    latest = dict(rows)
    return {category_id: amount for category_id, amount in latest.items() if amount is not None}


def set_amount(db: Session, category: Category, month: date, amount: Decimal | None) -> None:
    """Sets the budget from `month` on. Later entries are dropped, earlier months keep theirs."""
    db.execute(delete(Budget).where(Budget.category_id == category.id, Budget.valid_from > month))
    db.execute(
        insert(Budget)
        .values(category_id=category.id, valid_from=month, amount=amount)
        .on_conflict_do_update(index_elements=[Budget.category_id, Budget.valid_from], set_={"amount": amount})
    )


def _history(db: Session, category_id: int) -> dict[date, Decimal | None]:
    rows = db.execute(
        select(Budget.valid_from, Budget.amount).where(Budget.category_id == category_id).order_by(Budget.valid_from)
    ).all()
    return dict(rows)


def merge(db: Session, source: Category, target: Category) -> None:
    """Adds the budget history of `source` to the one of `target`, month by month.

    A budget that is ignored because `source` is no expense does not come back
    to life in an expense category.
    """
    added = _history(db, source.id)
    if not added or (source.kind != CategoryKind.expense and target.kind == CategoryKind.expense):
        return
    kept = _history(db, target.id)
    combined: dict[date, Decimal | None] = {}
    now_added: Decimal | None = None
    now_kept: Decimal | None = None
    for month in sorted(added.keys() | kept.keys()):
        now_added = added.get(month, now_added)
        now_kept = kept.get(month, now_kept)
        amounts = [a for a in (now_added, now_kept) if a is not None]
        combined[month] = sum(amounts, ZERO) if amounts else None
    db.execute(delete(Budget).where(Budget.category_id.in_([source.id, target.id])))
    db.add_all(Budget(category_id=target.id, valid_from=month, amount=amount) for month, amount in combined.items())
    db.flush()


def _shared_accounts(household_id: int) -> ColumnElement[bool]:
    return Transaction.account_id.in_(
        select(Account.id).where(Account.household_id == household_id, Account.shared.is_(True))
    )


def _private_accounts(user: User) -> list[ColumnElement[bool]]:
    return [
        Transaction.account_id.in_(visible_account_ids(user)),
        Transaction.account_id.in_(select(Account.id).where(Account.shared.is_(False))),
    ]


@dataclass
class _Spending:
    by_category: dict[int, Decimal]  # main categories include their subcategories
    total: Decimal
    uncategorized: Decimal


def _spending(
    db: Session, visible: Sequence[ColumnElement[bool]], household_id: int, start: date, end: date
) -> _Spending:
    report = reports.month_report(db, visible, household_id, start, end)
    by_category: dict[int, Decimal] = {}
    uncategorized = ZERO
    for main in report.expense_categories:
        if main.category_id is None:
            uncategorized = main.amount
            continue
        for bucket in (main, *main.children):
            if bucket.category_id is not None:
                by_category[bucket.category_id] = bucket.amount
    return _Spending(by_category, -report.expenses, uncategorized)


def overview(db: Session, user: User, month: str, start: date, end: date) -> BudgetOverviewOut:
    household_id = user.household_id
    amounts = active(db, household_id, start)
    shared = _spending(db, [_shared_accounts(household_id)], household_id, start, end)
    private = _spending(db, _private_accounts(user), household_id, start, end)
    categories = db.scalars(
        select(Category).where(Category.household_id == household_id).order_by(Category.sort_order, Category.name)
    ).all()
    mains = [c for c in categories if c.parent_id is None]

    budgets: list[BudgetOut] = []
    total_amount = total_spent = ZERO
    for main in mains:
        for category in [main, *(c for c in categories if c.parent_id == main.id)]:
            amount = amounts.get(category.id)
            if amount is None:
                continue
            spent = shared.by_category.get(category.id, ZERO)
            budgets.append(
                BudgetOut(
                    category_id=category.id,
                    name=category_name(category),
                    parent_id=category.parent_id,
                    amount=amount,
                    spent=spent,
                    private_spent=private.by_category.get(category.id, ZERO),
                )
            )
            # The budget of a main category already covers its subcategories
            if category.parent_id is None or main.id not in amounts:
                total_amount += amount
                total_spent += spent
    return BudgetOverviewOut(
        month=month,
        budgets=budgets,
        total_amount=total_amount,
        total_spent=total_spent,
        unbudgeted=shared.total - total_spent,
        uncategorized=shared.uncategorized,
    )


def average(db: Session, household_id: int, category_id: int, month: date) -> Decimal | None:
    """Average monthly spending on shared accounts in the six full months before `month`.

    Months before the first transaction on a shared account do not count.
    """
    visible = [_shared_accounts(household_id)]
    first = db.scalar(select(func.min(Transaction.budget_date)).where(*visible))
    if first is None:
        return None
    # Months that are not over yet are not full
    until = min(month, date.today().replace(day=1))
    months = [_add_months(until, -i) for i in range(1, AVERAGE_MONTHS + 1)]
    months = [m for m in months if m >= first.replace(day=1)]
    if not months:
        return None
    total = sum(
        (_spending(db, visible, household_id, m, _add_months(m, 1)).by_category.get(category_id, ZERO) for m in months),
        ZERO,
    )
    return (total / len(months)).quantize(Decimal("0.01"), ROUND_HALF_UP)
