"""Monthly and yearly budgets per category. The settings of the budget month are in routers/budget.py."""

from datetime import date

from fastapi import APIRouter, Query, status

from .. import budgets
from ..budget_month import month_bounds
from ..deps import DB, CurrentUser, get_category
from ..i18n import http_error
from ..models import BudgetPeriod, Category, CategoryKind, User
from ..schemas import BudgetIn, BudgetOverviewOut, BudgetSuggestionOut

router = APIRouter(prefix="/budgets", tags=["budgets"])

MONTH = Query(None, description="YYYY-MM, default: current month")


def _expense_category(db: DB, user: User, category_id: int) -> Category:
    category = get_category(db, user, category_id)
    if (category.parent or category).kind != CategoryKind.expense:
        raise http_error(status.HTTP_400_BAD_REQUEST, "budgets.expense_only")
    return category


@router.get("", response_model=BudgetOverviewOut)
def list_budgets(db: DB, user: CurrentUser, month: str | None = MONTH):
    """Active budgets of the month with their spending.

    `period` says whether the amount is for the month or the calendar year.
    `available` is the amount plus what earlier months `carried` over.
    `spent` and the totals count shared accounts only; `private_spent` counts the
    private accounts the user can see. Yearly budgets count the spending from
    January up to the month and are not part of the totals.
    """
    month = month or date.today().strftime("%Y-%m")
    start, end = month_bounds(month)
    return budgets.overview(db, user, month, start, end)


@router.put("/{category_id}", status_code=204)
def set_budget(category_id: int, data: BudgetIn, db: DB, user: CurrentUser):
    """Sets the budget from the given month on; `amount: null` ends it. Later entries are replaced."""
    category = _expense_category(db, user, category_id)
    start, _ = month_bounds(data.month)
    budgets.set_amount(db, category, start, data.period, data.amount, data.carry_over)
    db.commit()


@router.get("/{category_id}/suggestion", response_model=BudgetSuggestionOut)
def suggest_amount(
    category_id: int, db: DB, user: CurrentUser, month: str | None = MONTH, period: BudgetPeriod = BudgetPeriod.month
):
    """Suggested budget from the spending on shared accounts in the full months before `month`.

    Monthly: the average of the last six months. Yearly: the sum of the last twelve months.
    """
    category = _expense_category(db, user, category_id)
    start, _ = month_bounds(month or date.today().strftime("%Y-%m"))
    return BudgetSuggestionOut(amount=budgets.suggestion(db, user.household_id, category, start, period))
