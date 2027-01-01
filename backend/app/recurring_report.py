"""The report "fixed costs": reads the payments, runs the detection (see `recurring`) and adds up.

Only `booking_date` matters for the rhythm, so the budget month plays no part here; the average income
is the one of the overview, by budget month. A series is hidden for the household if it contains a
transaction listed in `hidden_recurring`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import recurring, reports
from .i18n import category_name
from .models import Account, Category, CategoryKind, HiddenRecurring, Transaction, TransactionSplit
from .schemas import RecurringItem, RecurringPriceChange, RecurringReportOut

ZERO = Decimal("0.00")
INCOME_MONTHS = 12


@dataclass
class _Found:
    series: recurring.Series
    account_id: int
    reference: date  # of the account


def _categories(db: Session, household_id: int) -> dict[int, Category]:
    return {c.id: c for c in db.scalars(select(Category).where(Category.household_id == household_id))}


def _is_transfer(categories: dict[int, Category], category_id: int | None) -> bool:
    if category_id is None:
        return False
    category = categories[category_id]
    return categories.get(category.parent_id or 0, category).kind == CategoryKind.transfer


def _detect(
    db: Session, visible: Sequence[ColumnElement[bool]], categories: dict[int, Category], reference: date
) -> tuple[list[_Found], dict[int, tuple[str, str | None, int | None]]]:
    """All series up to `reference`, and payee, custom name and category of each payment.

    A split transaction is one payment with its full amount. Its category is that of the largest
    share that is no transfer; it is left out only if every share is one. Cash accounts are left
    out: what is spent in cash is habit, not contract.
    """
    where = (
        *visible,
        Transaction.account_id.not_in(select(Account.id).where(Account.is_cash.is_(True))),
        Transaction.amount < 0,
        Transaction.booking_date >= recurring.shift_months(reference, -recurring.HISTORY_MONTHS),
        Transaction.booking_date <= reference,
    )
    rows = db.execute(
        select(
            Transaction.id,
            Transaction.account_id,
            Transaction.booking_date,
            Transaction.amount,
            Transaction.payee,
            Transaction.custom_name,
            Transaction.mandate_id,
            Transaction.category_id,
        ).where(*where)
    ).all()
    shares: dict[int, list[tuple[Decimal, int | None]]] = {}
    for transaction_id, amount, category_id in db.execute(
        select(TransactionSplit.transaction_id, TransactionSplit.amount, TransactionSplit.category_id)
        .join(Transaction, Transaction.id == TransactionSplit.transaction_id)
        .where(*where)
        .order_by(TransactionSplit.position)
    ):
        shares.setdefault(transaction_id, []).append((amount, category_id))

    details: dict[int, tuple[str, str | None, int | None]] = {}
    groups: dict[tuple[int, str], list[recurring.Payment]] = {}
    for row in rows:
        category_id = row.category_id
        if row.id in shares:
            others = [s for s in shares[row.id] if not _is_transfer(categories, s[1])]
            if not others:
                continue
            category_id = max(others, key=lambda s: abs(s[0]))[1]
        elif _is_transfer(categories, category_id):
            continue
        key = recurring.payee_key(row.payee)
        if not key:
            continue
        details[row.id] = (row.payee, row.custom_name, category_id)
        groups.setdefault((row.account_id, key), []).append(
            recurring.Payment(row.id, row.booking_date, -row.amount, row.mandate_id)
        )

    # An account that was not fetched for a while is judged as of its latest transaction, within limits
    newest = (
        select(Transaction.account_id, func.max(Transaction.booking_date))
        .where(*visible)
        .group_by(Transaction.account_id)
    )
    latest: dict[int, date] = {row[0]: row[1] for row in db.execute(newest)}
    earliest = reference - timedelta(days=recurring.STALE_ACCOUNT_DAYS)
    found = [
        _Found(series, account_id, max(min(reference, latest[account_id]), earliest))
        for (account_id, _), payments in groups.items()
        for series in recurring.find_series(payments)
    ]
    return found, details


def _income_average(db: Session, visible: Sequence[ColumnElement[bool]], month: date, running: date) -> Decimal | None:
    """Income per month over the twelve finished budget months up to `month`, those with data."""
    last = min(month, reports.add_months(running, -1))
    first = reports.first_data_month(db, visible)
    if first is None:
        return None
    totals = reports.history(db, visible, last, reports.add_months(last, 1), INCOME_MONTHS)
    average = reports.monthly_average([m.income for m in totals if m.month >= f"{first:%Y-%m}"])
    return average if average is not None and average > 0 else None


def recurring_report(
    db: Session,
    household_id: int,
    visible: Sequence[ColumnElement[bool]],
    month: date,
    reference: date,
    running: date,
) -> RecurringReportOut:
    """The series running on `reference`. `month` is the first day of the month asked for,
    `running` that of the month that is not over yet."""
    categories = _categories(db, household_id)
    found, details = _detect(db, visible, categories, reference)
    hidden = set(
        db.scalars(
            select(HiddenRecurring.transaction_id)
            .join(Transaction, Transaction.id == HiddenRecurring.transaction_id)
            .where(*visible)
        )
    )

    items = []
    for entry in found:
        series = entry.series
        if not recurring.is_running(series, entry.reference):
            continue
        last = series.last
        payee, custom_name, category_id = details[last.id]
        category = None if category_id is None else categories[category_id]
        change = recurring.recent_change(series, entry.reference)
        items.append(
            RecurringItem(
                transaction_id=last.id,
                name=custom_name or payee.strip(),
                search=recurring.search_term(payee),
                category_id=category_id,
                category_name=None if category is None else category_name(category),
                main_category_id=None if category is None else category.parent_id or category.id,
                rhythm=series.rhythm.name,
                amount=last.amount,
                monthly_amount=recurring.monthly_amount(last.amount, series.rhythm),
                last_date=last.day,
                count=len(series.run),
                account_id=entry.account_id,
                price_change=None
                if change is None
                else RecurringPriceChange(before=change.before, now=change.now, since=change.since),
                hidden=any(p.id in hidden for p in series.members),
            )
        )
    items.sort(key=lambda i: (-i.monthly_amount, i.name.casefold(), i.transaction_id))
    shown = [i for i in items if not i.hidden]
    return RecurringReportOut(
        month=f"{month:%Y-%m}",
        reference=reference,
        items=items,
        total_per_month=sum((i.monthly_amount for i in shown), ZERO),
        income_average=_income_average(db, visible, month, running),
        price_rises=sum(1 for i in shown if i.price_change and i.price_change.now > i.price_change.before),
    )


def set_hidden(
    db: Session,
    household_id: int,
    visible: Sequence[ColumnElement[bool]],
    transaction_id: int,
    hidden: bool,
    today: date,
) -> None:
    """Hides or shows the series of a transaction the user sees. Does not commit.

    Showing removes the entries of every transaction of the series.
    """
    if hidden:
        db.execute(insert(HiddenRecurring).values(transaction_id=transaction_id).on_conflict_do_nothing())
        return
    found, _ = _detect(db, visible, _categories(db, household_id), today)
    ids = {transaction_id}
    for entry in found:
        members = {p.id for p in entry.series.members}
        if transaction_id in members:
            ids |= members
    db.execute(delete(HiddenRecurring).where(HiddenRecurring.transaction_id.in_(ids)))
