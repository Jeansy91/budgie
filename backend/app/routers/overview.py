from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import ColumnElement

from .. import reports
from ..budget_month import month_bounds
from ..deps import DB, CurrentUser, visible_account_ids
from ..models import Transaction
from ..schemas import OverviewOut

router = APIRouter(prefix="/overview", tags=["overview"])


@router.get("", response_model=OverviewOut)
def overview(
    db: DB,
    user: CurrentUser,
    month: str | None = Query(None, description="YYYY-MM, default: current month"),
    account_id: int | None = None,
    history_months: int = Query(12, ge=1, le=36),
):
    """Monthly overview: income, expenses, totals per category and history.

    Totals are based on the budget month (`budget_date`): a salary paid at the
    end of a month counts towards the following month, see app/budget_month.py.
    Transfers between own accounts count as neither income nor expense.
    Uncategorized transactions count by their sign. Each share of a split
    transaction counts under its own category.
    """
    month = month or date.today().strftime("%Y-%m")
    start, end = month_bounds(month)

    visible: list[ColumnElement[bool]] = [Transaction.account_id.in_(visible_account_ids(user))]
    if account_id is not None:
        visible.append(Transaction.account_id == account_id)

    report = reports.month_report(db, visible, user.household_id, start, end)
    income_from_previous_month = reports.income_from_previous_month(db, visible, start, end)
    history = reports.history(db, visible, start, end, history_months)

    return OverviewOut(
        month=month,
        income=report.income,
        expenses=-report.expenses,
        net=report.income + report.expenses,
        transfers=report.transfers,
        income_from_previous_month=income_from_previous_month,
        uncategorized_count=report.uncategorized_count,
        expense_categories=report.expense_categories,
        income_categories=report.income_categories,
        history=history,
    )
