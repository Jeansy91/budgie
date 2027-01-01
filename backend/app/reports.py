"""Figures of the monthly overview: totals per category and the history of the last months.

All functions take `visible`, the conditions that limit the transactions to the accounts the user asks about.
Totals are based on the budget month (`budget_date`). Transfers between own accounts count as neither income nor
expense, uncategorized transactions count by their sign, and each share of a split transaction counts under its
own category.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import ColumnElement, and_, case, func, literal_column, select
from sqlalchemy.orm import Session, aliased

from .i18n import category_name, t
from .models import Category, CategoryKind, Transaction, TransactionSplit
from .schemas import CategorySum, MonthTotal

ZERO = Decimal("0.00")

# One line per transaction, or per share of a split transaction
_split_join = TransactionSplit.transaction_id == Transaction.id
_is_share = TransactionSplit.id.is_not(None)
_line_category = case((_is_share, TransactionSplit.category_id), else_=Transaction.category_id)
_line_amount = func.coalesce(TransactionSplit.amount, Transaction.amount)


def add_months(month: date, delta: int) -> date:
    """The first day of the month `delta` months after that of `month`."""
    index = month.year * 12 + month.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def first_data_month(db: Session, visible: Sequence[ColumnElement[bool]]) -> date | None:
    """Budget month of the first transaction. Earlier months have no data, which is not the same as zero."""
    first = db.scalar(select(func.min(Transaction.budget_date)).where(*visible))
    return None if first is None else first.replace(day=1)


def monthly_average(amounts: Sequence[Decimal]) -> Decimal | None:
    """Average of monthly amounts, rounded to cents. None without any."""
    if not amounts:
        return None
    return (sum(amounts, ZERO) / len(amounts)).quantize(Decimal("0.01"), ROUND_HALF_UP)


@dataclass
class MonthReport:
    income: Decimal
    expenses: Decimal  # negative for money spent
    transfers: Decimal
    uncategorized_count: int
    expense_categories: list[CategorySum]  # amounts as positive numbers, largest first
    income_categories: list[CategorySum]


def month_report(
    db: Session, visible: Sequence[ColumnElement[bool]], household_id: int, start: date, end: date
) -> MonthReport:
    """Totals per category of the budget month from `start` up to, but excluding, `end`.

    Uncategorized lines count by the sign of each single one, as in `history`, so there can be an uncategorized
    row among both the income and the expenses.
    """
    # Only uncategorized lines are split by sign; refunds stay with their category
    uncategorized_income = and_(_line_category.is_(None), _line_amount > literal_column("0"))
    rows = db.execute(
        select(
            _line_category,
            uncategorized_income,
            func.sum(_line_amount),
            func.count(Transaction.id).filter(~_is_share),
            # Split transactions by ID: one with several shares in a category counts once there
            func.array_agg(Transaction.id).filter(_is_share),
        )
        .select_from(Transaction)
        .outerjoin(TransactionSplit, _split_join)
        .where(*visible, Transaction.budget_date >= start, Transaction.budget_date < end)
        .group_by(_line_category, uncategorized_income)
    ).all()

    categories = {c.id: c for c in db.scalars(select(Category).where(Category.household_id == household_id))}

    income = expenses = transfers = ZERO
    uncategorized_count = 0
    # A split transaction can have uncategorized shares of both signs
    uncategorized_splits: set[int] = set()
    # Split transactions already counted per bucket (main and subcategory)
    counted: dict[int, set[int]] = {}
    groups: dict[CategoryKind, dict[int | None, CategorySum]] = {CategoryKind.expense: {}, CategoryKind.income: {}}

    def count_in(bucket: CategorySum, count: int, split_ids: set[int]) -> None:
        seen = counted.setdefault(id(bucket), set())
        bucket.count += count + len(split_ids - seen)
        seen |= split_ids

    def add(kind: CategoryKind, main_id: int | None, main_name: str, sub: Category | None, amount, count, split_ids):
        bucket = groups[kind].setdefault(
            main_id, CategorySum(category_id=main_id, name=main_name, amount=ZERO, count=0)
        )
        bucket.amount += amount
        count_in(bucket, count, split_ids)
        if sub is not None:
            child = next((c for c in bucket.children if c.category_id == sub.id), None)
            if child is None:
                child = CategorySum(category_id=sub.id, name=category_name(sub), amount=ZERO, count=0)
                bucket.children.append(child)
            child.amount += amount
            count_in(child, count, split_ids)

    for category_id, positive, amount, count, ids in rows:
        split_ids = set(ids or [])
        amount = Decimal(amount)
        category = categories.get(category_id) if category_id is not None else None
        if category is None:
            uncategorized_count += count
            uncategorized_splits |= split_ids
            kind = CategoryKind.income if positive else CategoryKind.expense
            add(kind, None, t("categories.none"), None, amount, count, split_ids)
        else:
            main = categories[category.parent_id] if category.parent_id else category
            kind = main.kind
            if kind == CategoryKind.transfer:
                transfers += amount
                continue
            sub = category if category.parent_id else None
            add(kind, main.id, category_name(main), sub, amount, count, split_ids)
        if kind == CategoryKind.income:
            income += amount
        else:
            expenses += amount

    def finish(kind: CategoryKind, sign: int) -> list[CategorySum]:
        # Expenses as positive amounts, sorted descending
        result = []
        for bucket in groups[kind].values():
            bucket.amount *= sign
            for child in bucket.children:
                child.amount *= sign
            bucket.children.sort(key=lambda c: c.amount, reverse=True)
            result.append(bucket)
        return sorted(result, key=lambda c: c.amount, reverse=True)

    return MonthReport(
        income=income,
        expenses=expenses,
        transfers=transfers,
        uncategorized_count=uncategorized_count + len(uncategorized_splits),
        expense_categories=finish(CategoryKind.expense, -1),
        income_categories=finish(CategoryKind.income, 1),
    )


def totals_by_month(
    db: Session, visible: Sequence[ColumnElement[bool]], start: date, end: date
) -> dict[tuple[date, int | None], Decimal]:
    """Signed sum per budget month (its first day) and category from `start` up to, but excluding, `end`.

    Counts the same lines as `month_report`. A subcategory is not added to its main category.
    """
    month_col = func.to_char(Transaction.budget_date, "YYYY-MM")
    rows = db.execute(
        select(month_col, _line_category, func.sum(_line_amount))
        .select_from(Transaction)
        .outerjoin(TransactionSplit, _split_join)
        .where(*visible, Transaction.budget_date >= start, Transaction.budget_date < end)
        .group_by(month_col, _line_category)
    ).all()
    return {(date.fromisoformat(f"{month}-01"), category_id): amount for month, category_id, amount in rows}


def totals_by_month_and_sign(
    db: Session, visible: Sequence[ColumnElement[bool]], start: date, end: date
) -> list[tuple[date, int | None, bool, Decimal]]:
    """Like `totals_by_month`, with the lines above zero summed apart from the others.

    Gives (first day of the month, category, above zero, signed sum). `history` counts uncategorized lines by
    the sign of each single one, which a net sum cannot tell.
    """
    month_col = func.to_char(Transaction.budget_date, "YYYY-MM")
    positive_col = _line_amount > literal_column("0")
    rows = db.execute(
        select(month_col, _line_category, positive_col, func.sum(_line_amount))
        .select_from(Transaction)
        .outerjoin(TransactionSplit, _split_join)
        .where(*visible, Transaction.budget_date >= start, Transaction.budget_date < end)
        .group_by(month_col, _line_category, positive_col)
    ).all()
    return [
        (date.fromisoformat(f"{month}-01"), category_id, positive, amount)
        for month, category_id, positive, amount in rows
    ]


def payee_totals(
    db: Session, visible: Sequence[ColumnElement[bool]], category_ids: set[int], start: date, end: date
) -> list[tuple[str, Decimal, int]]:
    """Signed sum and number of transactions per payee, as delivered by the bank, over the lines in `category_ids`.

    Counts the same lines as `month_report` from `start` up to, but excluding, `end`.
    """
    rows = db.execute(
        select(Transaction.payee, func.sum(_line_amount), func.count(Transaction.id.distinct()))
        .select_from(Transaction)
        .outerjoin(TransactionSplit, _split_join)
        .where(
            *visible,
            Transaction.budget_date >= start,
            Transaction.budget_date < end,
            _line_category.in_(category_ids),
        )
        .group_by(Transaction.payee)
    ).all()
    return [(payee, amount, count) for payee, amount, count in rows]


def income_from_previous_month(db: Session, visible: Sequence[ColumnElement[bool]], start: date, end: date) -> Decimal:
    """Income moved into the budget month from the previous calendar month."""
    return db.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            *visible,
            Transaction.budget_date >= start,
            Transaction.budget_date < end,
            Transaction.booking_date < start,
            Transaction.amount > 0,
        )
    ).scalar_one()


def history(
    db: Session, visible: Sequence[ColumnElement[bool]], start: date, end: date, history_months: int
) -> list[MonthTotal]:
    """Income and expenses of the last `history_months` budget months up to the one from `start` to `end`."""
    first_year, first_month = start.year, start.month - history_months + 1
    while first_month < 1:
        first_month += 12
        first_year -= 1
    hist_start = date(first_year, first_month, 1)
    parent = aliased(Category)
    month_col = func.to_char(Transaction.budget_date, "YYYY-MM")
    kind_col = func.coalesce(parent.kind, Category.kind)
    positive_col = _line_amount > literal_column("0")
    hist_rows = db.execute(
        select(month_col, kind_col, positive_col, func.sum(_line_amount))
        .select_from(Transaction)
        .outerjoin(TransactionSplit, _split_join)
        .outerjoin(Category, _line_category == Category.id)
        .outerjoin(parent, Category.parent_id == parent.id)
        .where(*visible, Transaction.budget_date >= hist_start, Transaction.budget_date < end)
        .group_by(month_col, kind_col, positive_col)
    ).all()
    months: dict[str, MonthTotal] = {}
    y, m = hist_start.year, hist_start.month
    for _ in range(history_months):
        key = f"{y:04d}-{m:02d}"
        months[key] = MonthTotal(month=key, income=ZERO, expenses=ZERO)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    for key, kind, positive, amount in hist_rows:
        if kind == CategoryKind.transfer or key not in months:
            continue
        is_income = kind == CategoryKind.income if kind is not None else positive
        if is_income:
            months[key].income += amount
        else:
            months[key].expenses -= amount
    return list(months.values())
