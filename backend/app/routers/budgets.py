"""Monthly budgets per category. The settings of the budget month are in routers/budget.py."""

from datetime import date

from fastapi import APIRouter, Query, status

from .. import budgets
from ..budget_month import month_bounds
from ..deps import DB, CurrentUser, get_category
from ..i18n import http_error
from ..models import Category, CategoryKind, User
from ..schemas import BudgetAverageOut, BudgetIn, BudgetOverviewOut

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

    `available` is the amount plus what earlier months `carried` over.
    `spent` and the totals count shared accounts only; `private_spent` counts the
    private accounts the user can see.
    """
    month = month or date.today().strftime("%Y-%m")
    start, end = month_bounds(month)
    return budgets.overview(db, user, month, start, end)


@router.put("/{category_id}", status_code=204)
def set_budget(category_id: int, data: BudgetIn, db: DB, user: CurrentUser):
    """Sets the budget from the given month on; `amount: null` ends it. Later entries are replaced."""
    category = _expense_category(db, user, category_id)
    start, _ = month_bounds(data.month)
    budgets.set_amount(db, category, start, data.amount, data.carry_over)
    db.commit()


@router.get("/{category_id}/average", response_model=BudgetAverageOut)
def average_spending(category_id: int, db: DB, user: CurrentUser, month: str | None = MONTH):
    """Average monthly spending on shared accounts over the six full months before `month`."""
    category = _expense_category(db, user, category_id)
    start, _ = month_bounds(month or date.today().strftime("%Y-%m"))
    return BudgetAverageOut(average=budgets.average(db, user.household_id, category.id, start))
