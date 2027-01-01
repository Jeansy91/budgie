"""Monthly and yearly budgets per category.

A budget applies from the month `valid_from` until the next entry of the same
category; an entry without an amount ends it. Its amount is for a month or for a
calendar year. A monthly entry can carry over: what is left or overspent then
moves to the next month, over the unbroken run of entries that carry over. A
yearly budget counts the spending since January. A subcategory with a yearly
budget does not count in the monthly budget of its main category.
Only categories whose main category is an expense have budgets. Entries of
other categories are kept but ignored, so changing the kind back restores them.

Spending comes from `reports`, like the monthly overview. What counts against a
budget is the spending on shared accounts, so every user sees the same figures.
Spending on private accounts is only reported to the users who can see them.
Nothing here commits.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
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
from .models import Account, Budget, BudgetPeriod, Category, CategoryKind, Transaction, User
from .schemas import BudgetOut, BudgetOverviewOut

ZERO = Decimal("0.00")
AVERAGE_MONTHS = 6
YEAR_MONTHS = 12


def _add_months(month: date, delta: int) -> date:
    index = month.year * 12 + month.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def _months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


class _Entry(NamedTuple):
    valid_from: date
    amount: Decimal | None
    carry_over: bool
    period: BudgetPeriod


@dataclass
class _Active:
    amount: Decimal
    period: BudgetPeriod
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
            # Yearly entries never carry over, so they end the run too
            if entry.amount is None or not entry.carry_over:
                break
            budgeted_before += entry.amount * _months_between(entry.valid_from, since)
            since = entry.valid_from
    return _Active(last.amount, last.period, last.carry_over, since, budgeted_before)


def _yearly_in(entries: Sequence[_Entry], month: date) -> bool:
    """Whether the history of one category has a yearly budget in `month`."""
    for entry in reversed(entries):
        if entry.valid_from <= month:
            return entry.amount is not None and entry.period == BudgetPeriod.year
    return False


def _histories(db: Session, household_id: int, month: date) -> dict[int, list[_Entry]]:
    """Budget entries up to `month` per expense category, oldest first."""
    rows = db.execute(
        select(Budget.category_id, Budget.valid_from, Budget.amount, Budget.carry_over, Budget.period)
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
    for category_id, valid_from, amount, carry_over, period in rows:
        histories[category_id].append(_Entry(valid_from, amount, carry_over, period))
    return histories


def monthly_line(
    db: Session,
    user: User,
    category: Category,
    months: Sequence[date],
    totals: Mapping[tuple[date, int | None], Decimal],
) -> tuple[dict[date, Decimal], bool]:
    """The monthly budget of `category` in each of the `months` (ascending) that has one, without carry-over.

    `totals` are the figures of `reports.totals_by_month` over all accounts the user sees. The flag
    says that spending in a month with a budget does not fully count against it: it is on a private
    account, or in a subcategory left out because of its yearly budget.
    """
    histories = _histories(db, user.household_id, months[-1])
    amounts: dict[date, Decimal] = {}
    for month in months:
        for entry in reversed(histories.get(category.id, [])):
            if entry.valid_from <= month:
                if entry.amount is not None and entry.period == BudgetPeriod.month:
                    amounts[month] = entry.amount
                break
    if not amounts:
        return amounts, False

    children = [c.id for c in category.children]
    counted = [category.id, *children]
    private = reports.totals_by_month(db, _private_accounts(user), months[0], _add_months(months[-1], 1))
    partial = any(private.get((month, category_id)) for month in amounts for category_id in counted) or any(
        totals.get((month, child)) and _yearly_in(histories.get(child, []), month)
        for month in amounts
        for child in children
    )
    return amounts, partial


def set_amount(
    db: Session, category: Category, month: date, period: BudgetPeriod, amount: Decimal | None, carry_over: bool
) -> None:
    """Sets the budget from `month` on. Later entries are dropped, earlier months keep theirs."""
    carry_over = carry_over and amount is not None and period == BudgetPeriod.month
    values = {"amount": amount, "carry_over": carry_over, "period": period}
    db.execute(delete(Budget).where(Budget.category_id == category.id, Budget.valid_from > month))
    db.execute(
        insert(Budget)
        .values(category_id=category.id, valid_from=month, **values)
        .on_conflict_do_update(index_elements=[Budget.category_id, Budget.valid_from], set_=values)
    )


def _history(db: Session, category_id: int) -> dict[date, _Entry]:
    rows = db.execute(
        select(Budget.valid_from, Budget.amount, Budget.carry_over, Budget.period)
        .where(Budget.category_id == category_id)
        .order_by(Budget.valid_from)
    ).all()
    return {row.valid_from: _Entry(*row) for row in rows}


def _merged(month: date, added: _Entry, kept: _Entry) -> _Entry:
    """The entry from `month` on, when the source has `added` and the target `kept` then."""
    if kept.amount is None:
        return added._replace(valid_from=month)
    if added.amount is None or added.period != kept.period:
        return kept._replace(valid_from=month)
    return kept._replace(valid_from=month, amount=kept.amount + added.amount)


def merge(db: Session, source: Category, target: Category) -> None:
    """Combines the budget history of `source` with the one of `target`, month by month.

    Amounts for the same period are added up, with the carry-over of `target`. For different
    periods the budget of `target` applies. A month with only one budget keeps that one.
    A budget that is ignored because `source` is no expense does not come back
    to life in an expense category.
    """
    added = _history(db, source.id)
    if not added or (source.kind != CategoryKind.expense and target.kind == CategoryKind.expense):
        return
    kept = _history(db, target.id)
    combined: list[_Entry] = []
    now_added = now_kept = _Entry(date.min, None, False, BudgetPeriod.month)
    for month in sorted(added.keys() | kept.keys()):
        now_added = added.get(month, now_added)
        now_kept = kept.get(month, now_kept)
        combined.append(_merged(month, now_added, now_kept))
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
    db: Session,
    categories: Sequence[Category],
    histories: dict[int, list[_Entry]],
    household_id: int,
    budgets: dict[int, _Active],
    month: date,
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
        # The budget of a main category also covers its subcategories,
        # except the ones that had a yearly budget then
        parent_id = parents.get(category_id)
        if _yearly_in(histories.get(category_id, []), spent_in):
            parent_id = None
        for covering in (category_id, parent_id):
            if covering in carrying and spent_in >= carrying[covering].since:
                carried[covering] += total  # spending is negative
    return carried


def _since_january(
    db: Session, visible: Sequence[ColumnElement[bool]], categories: Sequence[Category], month: date
) -> dict[int, Decimal]:
    """Spending per category from January up to and including `month`. Main categories include their subcategories."""
    parents = {c.id: c.parent_id for c in categories}
    spent: defaultdict[int, Decimal] = defaultdict(lambda: ZERO)
    totals = reports.totals_by_month(db, visible, month.replace(month=1), _add_months(month, 1))
    for (_, category_id), total in totals.items():
        if category_id is None:
            continue
        for covering in (category_id, parents.get(category_id)):
            if covering is not None:
                spent[covering] -= total
    return dict(spent)


def overview(db: Session, user: User, month: str, start: date, end: date) -> BudgetOverviewOut:
    household_id = user.household_id
    histories = _histories(db, household_id, start)
    found = {category_id: _active_budget(entries, start) for category_id, entries in histories.items()}
    current = {category_id: budget for category_id, budget in found.items() if budget is not None}
    shared = _spending(db, [_shared_accounts(household_id)], household_id, start, end)
    private = _spending(db, _private_accounts(user), household_id, start, end)
    categories = db.scalars(
        select(Category).where(Category.household_id == household_id).order_by(Category.sort_order, Category.name)
    ).all()
    mains = [c for c in categories if c.parent_id is None]
    carried = _carried(db, categories, histories, household_id, current, start)
    yearly = {category_id for category_id, b in current.items() if b.period == BudgetPeriod.year}
    shared_year: dict[int, Decimal] = {}
    private_year: dict[int, Decimal] = {}
    if yearly:
        shared_year = _since_january(db, [_shared_accounts(household_id)], categories, start)
        private_year = _since_january(db, _private_accounts(user), categories, start)

    budgets: list[BudgetOut] = []
    total_available = total_spent = covered = ZERO
    for main in mains:
        children = [c for c in categories if c.parent_id == main.id]
        # Left out of a monthly budget of the main category
        left_out = [c.id for c in children if c.id in yearly]
        for category in [main, *children]:
            budget = current.get(category.id)
            if budget is None:
                continue
            is_yearly = budget.period == BudgetPeriod.year
            spent_by = shared_year if is_yearly else shared.by_category
            private_by = private_year if is_yearly else private.by_category
            spent = spent_by.get(category.id, ZERO)
            private_spent = private_by.get(category.id, ZERO)
            leaves_out_yearly = False
            if category.parent_id is None and not is_yearly:
                for child_id in left_out:
                    child_spent = shared.by_category.get(child_id, ZERO)
                    child_private = private.by_category.get(child_id, ZERO)
                    spent -= child_spent
                    private_spent -= child_private
                    leaves_out_yearly = leaves_out_yearly or child_spent != 0 or child_private != 0
            available = budget.amount + carried.get(category.id, ZERO)
            budgets.append(
                BudgetOut(
                    category_id=category.id,
                    name=category_name(category),
                    parent_id=category.parent_id,
                    period=budget.period,
                    amount=budget.amount,
                    carry_over=budget.carry_over,
                    carried=carried.get(category.id, ZERO),
                    available=available,
                    spent=spent,
                    private_spent=private_spent,
                    leaves_out_yearly=leaves_out_yearly,
                )
            )
            # A monthly budget of the main category already covers its monthly subcategories
            main_budget = current.get(main.id)
            main_monthly = main_budget is not None and main_budget.period == BudgetPeriod.month
            if not is_yearly and (category.parent_id is None or not main_monthly):
                total_available += available
                total_spent += spent
        # Any budget covers, monthly or yearly; that of the main category covers everything
        for category_id in [main.id] if main.id in current else [c.id for c in children if c.id in current]:
            covered += shared.by_category.get(category_id, ZERO)
    return BudgetOverviewOut(
        month=month,
        budgets=budgets,
        total_available=total_available,
        total_spent=total_spent,
        unbudgeted=shared.total - covered,
        uncategorized=shared.uncategorized,
    )


def suggestion(db: Session, household_id: int, category: Category, month: date, period: BudgetPeriod) -> Decimal | None:
    """A suggested amount from the spending on shared accounts in the full months before `month`.

    Monthly: the average of the last six months. Months before the first transaction on a shared
    account do not count. A main category leaves out its subcategories with a yearly budget in
    `month`, as its monthly budget would.
    Yearly: the sum of the last twelve months, only with that much data.
    """
    visible = [_shared_accounts(household_id)]
    first = db.scalar(select(func.min(Transaction.budget_date)).where(*visible))
    if first is None:
        return None
    # Months that are not over yet are not full
    until = min(month, date.today().replace(day=1))
    wanted = YEAR_MONTHS if period == BudgetPeriod.year else AVERAGE_MONTHS
    months = sum(_add_months(until, -i) >= first.replace(day=1) for i in range(1, wanted + 1))
    if months == 0 or (period == BudgetPeriod.year and months < wanted):
        return None

    counted = {category.id, *(c.id for c in category.children)}
    if period == BudgetPeriod.month:
        histories = _histories(db, household_id, month)
        counted -= {c.id for c in category.children if _yearly_in(histories.get(c.id, []), month)}
    totals = reports.totals_by_month(db, visible, _add_months(until, -months), until)
    total = -sum((amount for (_, category_id), amount in totals.items() if category_id in counted), ZERO)
    if period == BudgetPeriod.month:
        total /= months
    return total.quantize(Decimal("0.01"), ROUND_HALF_UP)
