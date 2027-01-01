"""Reports over several months."""

from datetime import date, timedelta

from fastapi import APIRouter, Query, status
from sqlalchemy import ColumnElement

from ..budget_month import month_bounds
from ..category_report import category_report
from ..deps import DB, CurrentUser, get_category, get_transaction, visible_account_ids
from ..i18n import http_error
from ..models import CategoryKind, Transaction
from ..recurring_report import recurring_report, set_hidden
from ..schemas import CategoryReportOut, RecurringHiddenIn, RecurringReportOut, YearReportOut
from ..year_report import year_report

router = APIRouter(prefix="/reports", tags=["reports"])


def current_day() -> date:
    """The clock of the reports, replaced in tests."""
    return date.today()


def _visible(user: CurrentUser, account_id: int | None) -> list[ColumnElement[bool]]:
    """The transactions a report counts: the accounts the user sees, or one of them."""
    visible: list[ColumnElement[bool]] = [Transaction.account_id.in_(visible_account_ids(user))]
    if account_id is not None:
        visible.append(Transaction.account_id == account_id)
    return visible


@router.get("/year", response_model=YearReportOut)
def overview_of_year(
    db: DB,
    user: CurrentUser,
    year: int | None = Query(None, description="Calendar year of the budget months, default: current year"),
    account_id: int | None = None,
):
    """Income and expense categories by month for one year, compared with the year before.

    Counts like the monthly overview: by budget month, shares in their own category, refunds reduce,
    transfers are left out. Uncategorized lines count by their sign, as in the history of the overview.
    Amounts are null for months before the first transaction on the counted accounts and for months
    to come without bookings. The comparison uses the months that are over and have data in both years.
    """
    today = current_day()
    year = today.year if year is None else year
    # Four digits; like `month_bounds`, keeps the year before and after within the range of `date`
    if not 1900 <= year <= 9998:
        raise http_error(status.HTTP_400_BAD_REQUEST, "reports.bad_year")
    return year_report(db, user.household_id, _visible(user, account_id), year, today.replace(day=1))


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

    return category_report(
        db, user, _visible(user, account_id), category, start, today.replace(day=1), account_id is not None
    )


@router.get("/recurring", response_model=RecurringReportOut)
def recurring_payments(
    db: DB,
    user: CurrentUser,
    month: str | None = Query(None, description="YYYY-MM, as of the end of this month, default: current month"),
    account_id: int | None = None,
):
    """Recurring payments ("fixed costs") running at the end of the month, at most today.

    Detected from the outgoing transactions of the last 37 months by booking date, transfers and cash
    accounts left out. Each account is judged as of its latest transaction, but at most 60 days before
    the reference day. Yearly and other longer rhythms are
    converted to an amount per month. Hidden series are listed and flagged, but not counted in the total
    and the price rises. `income_average` is the income per month of the overview over the finished
    months with data among the last twelve.
    """
    today = current_day()
    start, end = month_bounds(month or f"{today:%Y-%m}")
    reference = min(end - timedelta(days=1), today)
    return recurring_report(db, user.household_id, _visible(user, account_id), start, reference, today.replace(day=1))


@router.put("/recurring/{transaction_id}/hidden", status_code=status.HTTP_204_NO_CONTENT)
def hide_recurring(transaction_id: int, body: RecurringHiddenIn, db: DB, user: CurrentUser):
    """Hides the series containing the transaction for the household, or shows it again."""
    get_transaction(db, user, transaction_id)
    set_hidden(db, user.household_id, _visible(user, None), transaction_id, body.hidden, current_day())
    db.commit()
