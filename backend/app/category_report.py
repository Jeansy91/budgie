"""The history of one category: twelve budget months, compared with the year before.

Counts like the monthly overview (see `reports`). Months before the first transaction on the
counted accounts have no data, which is not the same as zero. Average and comparison only use
months that are over. The caller passes the running month, so nothing here reads the clock.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from . import budgets, reports
from .models import Category, CategoryKind, Transaction, User
from .schemas import CategoryReportOut, ReportComparison, ReportMonth, ReportPayee

ZERO = Decimal("0.00")
MONTHS = 12
TOP_PAYEES = 5


def _add_months(month: date, delta: int) -> date:
    index = month.year * 12 + month.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def _top_payees(rows: Sequence[tuple[str, Decimal, int]], sign: int) -> tuple[list[ReportPayee], Decimal, int]:
    """The largest payees, the sum of all positive ones and the number of transactions.

    Case and surrounding whitespace do not tell payees apart. The name is the most used spelling.
    """
    groups: dict[str, list[tuple[str, Decimal, int]]] = {}
    for payee, amount, count in rows:
        name = payee.strip()
        groups.setdefault(name.casefold(), []).append((name, amount * sign, count))
    payees = []
    for spellings in groups.values():
        amount = sum((a for _, a, _ in spellings), ZERO)
        if amount > 0:
            name = min(spellings, key=lambda s: (-s[2], s[0]))[0]
            payees.append(ReportPayee(name=name, amount=amount, count=sum(c for _, _, c in spellings)))
    payees.sort(key=lambda p: (-p.amount, p.name.casefold()))
    total = sum((p.amount for p in payees), ZERO)
    return payees[:TOP_PAYEES], total, sum(count for _, _, count in rows)


def category_report(
    db: Session,
    user: User,
    visible: Sequence[ColumnElement[bool]],
    category: Category,
    month: date,
    running: date,
    single_account: bool,
) -> CategoryReportOut:
    """The twelve budget months up to `month` (first day). `running` is the month that is not over yet.

    `visible` limits the transactions to the accounts asked about. Budgets are about the whole
    household, so there are none for a single account.
    """
    months = [_add_months(month, i) for i in range(1 - MONTHS, 1)]
    start, end = months[0], _add_months(month, 1)
    counted = {category.id, *(c.id for c in category.children)}
    sign = 1 if (category.parent or category).kind == CategoryKind.income else -1

    first = db.scalar(select(func.min(Transaction.budget_date)).where(*visible))
    first_month = None if first is None else first.replace(day=1)
    totals = reports.totals_by_month(db, visible, _add_months(start, -MONTHS), end)

    def value(of: date) -> Decimal | None:
        if first_month is None or of < first_month:
            return None
        lines = [totals[of, c] for c in counted if (of, c) in totals]
        # A month still to come has no data unless something is booked for it already
        if not lines and of > running:
            return None
        # Adding zero turns "-0.00" into "0.00"
        return sum(lines, ZERO) * sign + ZERO

    line: dict[date, Decimal] = {}
    partial = False
    if not single_account and sign < 0:
        line, partial = budgets.monthly_line(db, user, category, months, totals)

    values = {m: (value(m), value(_add_months(m, -MONTHS))) for m in months}
    over = [values[m] for m in months if m < running]
    known = [amount for amount, _ in over if amount is not None]
    pairs = [(amount, previous) for amount, previous in over if amount is not None and previous is not None]
    payees, payee_total, count = _top_payees(reports.payee_totals(db, visible, counted, start, end), sign)

    return CategoryReportOut(
        category_id=category.id,
        month=f"{month:%Y-%m}",
        months=[
            ReportMonth(
                month=f"{m:%Y-%m}",
                amount=values[m][0],
                previous=values[m][1],
                budget=line.get(m),
                running=m == running,
            )
            for m in months
        ],
        count=count,
        average=(sum(known, ZERO) / len(known)).quantize(Decimal("0.01"), ROUND_HALF_UP) if known else None,
        comparison=ReportComparison(
            current=sum((a for a, _ in pairs), ZERO),
            previous=sum((p for _, p in pairs), ZERO),
            months=len(pairs),
        )
        if pairs
        else None,
        budget_partial=partial,
        payees=payees,
        payee_total=payee_total,
    )
