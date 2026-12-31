"""Monthly budgets per category.

A budget applies from the month `valid_from` until the next entry of the same
category; an entry without an amount ends it. An entry can carry over: what is
left or overspent then moves to the next month, over the unbroken run of entries
that carry over. Only categories whose main category is an expense have budgets.
Entries of other categories are kept but ignored, so changing the kind back
restores them.

Spending comes from `reports`, like the monthly overview. What counts against a
budget is the spending on shared accounts, so every user sees the same figures.
Spending on private accounts is only reported to the users who can see them.
Nothing here commits.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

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


def _months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


class _Entry(NamedTuple):
    valid_from: date
    amount: Decimal | None
    carry_over: bool


@dataclass
class _Active:
    amount: Decimal
    carry_over: bool
    # First month whose remainder is carried into the shown one (the shown month itself: none)
    since: date
    # What was budgeted from `since` up to, but excluding, the shown month
    budgeted_before: Decimal


def _active_budget(entries: Sequence[_Entry], month: date) -> _Active | None:
    """The budget in `month`, from the history of one category up to that month."""
    last = entries[-1]
    if last.amount is None:
        return None
    since = month
    budgeted_before = ZERO
    if last.carry_over:
        for entry in reversed(entries):
            if entry.amount is None or not entry.carry_over:
                break
            budgeted_before += entry.amount * _months_between(entry.valid_from, since)
            since = entry.valid_from
    return _Active(last.amount, last.carry_over, since, budgeted_before)


def active(db: Session, household_id: int, month: date) -> dict[int, _Active]:
    """Budget per expense category in the month starting at `month`."""
    rows = db.execute(
        select(Budget.category_id, Budget.valid_from, Budget.amount, Budget.carry_over)
        .join(Category, Category.id == Budget.category_id)
        .where(
            Category.household_id == household_id,
            # Subcategories always have the kind of their main category
            Category.kind == CategoryKind.expense,
            Budget.valid_from <= month,
        )
        .order_by(Budget.valid_from)
    ).all()
    histories: defaultdict[int, list[_Entry]] = defaultdict(list)
    for category_id, valid_from, amount, carry_over in rows:
        histories[category_id].append(_Entry(valid_from, amount, carry_over))
    found = {category_id: _active_budget(entries, month) for category_id, entries in histories.items()}
    return {category_id: budget for category_id, budget in found.items() if budget is not None}


def set_amount(db: Session, category: Category, month: date, amount: Decimal | None, carry_over: bool) -> None:
    """Sets the budget from `month` on. Later entries are dropped, earlier months keep theirs."""
    values = {"amount": amount, "carry_over": carry_over and amount is not None}
    db.execute(delete(Budget).where(Budget.category_id == category.id, Budget.valid_from > month))
    db.execute(
        insert(Budget)
        .values(category_id=category.id, valid_from=month, **values)
        .on_conflict_do_update(index_elements=[Budget.category_id, Budget.valid_from], set_=values)
    )


def _history(db: Session, category_id: int) -> dict[date, _Entry]:
    rows = db.execute(
        select(Budget.valid_from, Budget.amount, Budget.carry_over)
        .where(Budget.category_id == category_id)
        .order_by(Budget.valid_from)
    ).all()
    return {row.valid_from: _Entry(*row) for row in rows}


def merge(db: Session, source: Category, target: Category) -> None:
    """Adds the budget history of `source` to the one of `target`, month by month.

    A month carries over as `target` says if it has a budget then, else as `source` says.
    A budget that is ignored because `source` is no expense does not come back
    to life in an expense category.
    """
    added = _history(db, source.id)
    if not added or (source.kind != CategoryKind.expense and target.kind == CategoryKind.expense):
        return
    kept = _history(db, target.id)
    combined: list[_Entry] = []
    now_added = now_kept = _Entry(date.min, None, False)
    for month in sorted(added.keys() | kept.keys()):
        now_added = added.get(month, now_added)
        now_kept = kept.get(month, now_kept)
        amounts = [e.amount for e in (now_added, now_kept) if e.amount is not None]
        carry_over = (now_kept if now_kept.amount is not None else now_added).carry_over
        combined.append(_Entry(month, sum(amounts, ZERO) if amounts else None, carry_over))
    db.execute(delete(Budget).where(Budget.category_id.in_([source.id, target.id])))
    db.add_all(Budget(category_id=target.id, **entry._asdict()) for entry in combined)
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


def _carried(
    db: Session, household_id: int, categories: Sequence[Category], budgets: dict[int, _Active], month: date
) -> dict[int, Decimal]:
    """What earlier months left over or overspent, per category that carries something into `month`."""
    carrying = {category_id: b for category_id, b in budgets.items() if b.since < month}
    if not carrying:
        return {}
    carried = {category_id: b.budgeted_before for category_id, b in carrying.items()}
    parents = {c.id: c.parent_id for c in categories}
    first = min(b.since for b in carrying.values())
    totals = reports.totals_by_month(db, [_shared_accounts(household_id)], first, month)
    for (spent_in, category_id), total in totals.items():
        if category_id is None:
            continue
        # The budget of a main category also covers its subcategories
        for covering in (category_id, parents.get(category_id)):
            if covering in carrying and spent_in >= carrying[covering].since:
                carried[covering] += total  # spending is negative
    return carried


def overview(db: Session, user: User, month: str, start: date, end: date) -> BudgetOverviewOut:
    household_id = user.household_id
    current = active(db, household_id, start)
    shared = _spending(db, [_shared_accounts(household_id)], household_id, start, end)
    private = _spending(db, _private_accounts(user), household_id, start, end)
    categories = db.scalars(
        select(Category).where(Category.household_id == household_id).order_by(Category.sort_order, Category.name)
    ).all()
    mains = [c for c in categories if c.parent_id is None]
    carried = _carried(db, household_id, categories, current, start)

    budgets: list[BudgetOut] = []
    total_available = total_spent = ZERO
    for main in mains:
        for category in [main, *(c for c in categories if c.parent_id == main.id)]:
            budget = current.get(category.id)
            if budget is None:
                continue
            available = budget.amount + carried.get(category.id, ZERO)
            spent = shared.by_category.get(category.id, ZERO)
            budgets.append(
                BudgetOut(
                    category_id=category.id,
                    name=category_name(category),
                    parent_id=category.parent_id,
                    amount=budget.amount,
                    carry_over=budget.carry_over,
                    carried=carried.get(category.id, ZERO),
                    available=available,
                    spent=spent,
                    private_spent=private.by_category.get(category.id, ZERO),
                )
            )
            # The budget of a main category already covers its subcategories
            if category.parent_id is None or main.id not in current:
                total_available += available
                total_spent += spent
    return BudgetOverviewOut(
        month=month,
        budgets=budgets,
        total_available=total_available,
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
