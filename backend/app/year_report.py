"""The yearly overview: categories by budget month for one calendar year, compared with the year before.

Counts like the monthly overview (see `reports`); uncategorized lines count by their sign, as in its
history. Months before the first transaction on the counted accounts have no data, which is not the
same as zero. Average and comparison only use months that are over. The caller passes the running
month, so nothing here reads the clock.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from . import reports
from .i18n import category_name, t
from .models import Category, CategoryKind
from .schemas import YearCategory, YearCompared, YearMonth, YearReportOut, YearSum

ZERO = Decimal("0.00")

# Booked sum per month (its first day). A month without a booking is missing.
Lines = dict[date, Decimal]


def _add(lines: Lines, month: date, amount: Decimal) -> None:
    lines[month] = lines.get(month, ZERO) + amount


class _Year:
    """The months of the year and what they can be compared with."""

    def __init__(self, year: int, first_month: date | None, running: date, booked: set[date]):
        self.running = running
        self.months = [date(year, m, 1) for m in range(1, 13)]
        self.previous = [reports.add_months(m, -12) for m in self.months]
        with_data = set() if first_month is None else {m for m in self.months + self.previous if m >= first_month}
        # A month still to come has no data unless something is booked for it already
        self.with_data = {m for m in with_data if m <= running or m in booked}
        self.has_previous = any(m in self.with_data for m in self.previous)
        self.compared = [m for m in self.months if m < running and reports.add_months(m, -12) in self.with_data]

    def amounts(self, lines: Lines, sign: int) -> dict:
        """The fields of `YearAmounts`. Adding zero turns "-0.00" into "0.00"."""

        def value(month: date) -> Decimal:
            return lines.get(month, ZERO) * sign + ZERO

        def total(months: Sequence[date]) -> Decimal:
            return sum((value(m) for m in months), ZERO)

        return {
            "amounts": [
                value(m) if m in self.with_data and (m <= self.running or m in lines) else None for m in self.months
            ],
            "total": total(self.months),
            "previous_total": total(self.previous) if self.has_previous else None,
            "compared_current": total(self.compared) if self.compared else None,
            "compared_previous": total([reports.add_months(m, -12) for m in self.compared]) if self.compared else None,
        }

    def section(self, lines: Lines, sign: int) -> YearSum:
        """A sum over all categories: a month has a value as soon as anything is booked in it."""
        filled = {m: lines.get(m, ZERO) for m in self.with_data}
        amounts = self.amounts(filled, sign)
        over = [amounts["amounts"][i] for i, m in enumerate(self.months) if m < self.running and m in self.with_data]
        return YearSum(**amounts, average=reports.monthly_average(over))


def _largest_first(rows: list[YearCategory]) -> list[YearCategory]:
    return sorted(rows, key=lambda r: (-r.total, -(r.previous_total or ZERO), r.name.casefold()))


def year_report(
    db: Session,
    household_id: int,
    visible: Sequence[ColumnElement[bool]],
    year: int,
    running: date,
) -> YearReportOut:
    """The calendar year `year` of budget months. `running` is the month that is not over yet.

    `visible` limits the transactions to the accounts asked about.
    """
    categories = {c.id: c for c in db.scalars(select(Category).where(Category.household_id == household_id))}
    rows = reports.totals_by_month_and_sign(db, visible, date(year - 1, 1, 1), date(year + 1, 1, 1))

    # Signed lines per kind: of the whole section, per main category and per subcategory (None: uncategorized)
    kinds = (CategoryKind.income, CategoryKind.expense)
    sections: dict[CategoryKind, Lines] = {kind: {} for kind in kinds}
    mains: dict[CategoryKind, dict[int | None, Lines]] = {kind: {} for kind in kinds}
    subs: dict[int, dict[int, Lines]] = {}
    booked: set[date] = set()
    for month, category_id, positive, amount in rows:
        category = None if category_id is None else categories[category_id]
        if category is None:
            kind = CategoryKind.income if positive else CategoryKind.expense
            main_id = None
        else:
            main = categories[category.parent_id] if category.parent_id else category
            kind, main_id = main.kind, main.id
            if kind == CategoryKind.transfer:
                continue
        booked.add(month)
        _add(sections[kind], month, amount)
        _add(mains[kind].setdefault(main_id, {}), month, amount)
        if category is not None and category.parent_id:
            _add(subs.setdefault(category.parent_id, {}).setdefault(category.id, {}), month, amount)

    calendar = _Year(year, reports.first_data_month(db, visible), running, booked)

    def row(category_id: int | None, lines: Lines, sign: int) -> YearCategory:
        return YearCategory(
            category_id=category_id,
            name=t("categories.none") if category_id is None else category_name(categories[category_id]),
            children=[]
            if category_id is None
            else _largest_first([row(sub, own, sign) for sub, own in subs.get(category_id, {}).items()]),
            **calendar.amounts(lines, sign),
        )

    def table(kind: CategoryKind, sign: int) -> list[YearCategory]:
        return _largest_first([row(main_id, lines, sign) for main_id, lines in mains[kind].items()])

    # Expenses are shown as positive amounts
    net: Lines = {}
    for lines in sections.values():
        for month, amount in lines.items():
            _add(net, month, amount)

    compared = calendar.compared
    return YearReportOut(
        year=year,
        has_data=any(m.year == year for m in booked),
        months=[YearMonth(month=f"{m:%Y-%m}", running=m == running) for m in calendar.months],
        compared=YearCompared(months=len(compared), first=f"{compared[0]:%Y-%m}", last=f"{compared[-1]:%Y-%m}")
        if compared
        else None,
        income=calendar.section(sections[CategoryKind.income], 1),
        expenses=calendar.section(sections[CategoryKind.expense], -1),
        net=calendar.section(net, 1),
        income_categories=table(CategoryKind.income, 1),
        expense_categories=table(CategoryKind.expense, -1),
    )
