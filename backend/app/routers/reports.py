"""Reports over several months."""

from datetime import date

from fastapi import APIRouter, Query, status
from sqlalchemy import ColumnElement

from ..budget_month import month_bounds
from ..category_report import category_report
from ..deps import DB, CurrentUser, get_category, visible_account_ids
from ..i18n import http_error
from ..models import CategoryKind, Transaction
from ..schemas import CategoryReportOut

router = APIRouter(prefix="/reports", tags=["reports"])


def current_day() -> date:
    """The clock of the reports, replaced in tests."""
    return date.today()


@router.get("/category/{category_id}", response_model=CategoryReportOut)
def history_of_category(
    category_id: int,
    db: DB,
    user: CurrentUser,
    month: str | None = Query(None, description="YYYY-MM, last month shown, default: current month"),
    account_id: int | None = None,
):
    """Twelve budget months of an expense or income category, compared with the year before.

    Counts like the monthly overview. A main category includes its subcategories. `amount` is what
    was spent or received; it is null for months before the first transaction on the counted
    accounts. `average` and `comparison` use the months that are over and have data. `budget` is
    the monthly budget valid then, without carry-over; there is none with `account_id`.
    """
    category = get_category(db, user, category_id)
    if (category.parent or category).kind == CategoryKind.transfer:
        raise http_error(status.HTTP_400_BAD_REQUEST, "reports.no_transfers")
    today = current_day()
    start, _ = month_bounds(month or f"{today:%Y-%m}")

    visible: list[ColumnElement[bool]] = [Transaction.account_id.in_(visible_account_ids(user))]
    if account_id is not None:
        visible.append(Transaction.account_id == account_id)
    return category_report(db, user, visible, category, start, today.replace(day=1), account_id is not None)
