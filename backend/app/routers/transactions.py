from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import splits
from ..ai import service as ai
from ..assignment import assign, clear_suggestion, unassign
from ..deps import (
    DB,
    CurrentUser,
    get_cash_account,
    get_category,
    get_transaction,
    get_visible_account,
    household_transactions,
    visible_account_ids,
)
from ..i18n import http_error
from ..models import (
    BudgetShift,
    CategorySource,
    Rule,
    RuleField,
    RuleMatch,
    Transaction,
)
from ..receipts.service import flip_receipt_signs
from ..rules import apply_rules
from ..schemas import (
    RuleOut,
    TransactionDetail,
    TransactionIn,
    TransactionOut,
    TransactionPage,
    TransactionPatch,
    TransactionPatchOut,
)
from ..serializers import attach_links, rule_out, transaction_out
from ..transaction_query import TransactionFilters, direction_sums, filtered_query

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=TransactionPage)
def list_transactions(
    db: DB,
    user: CurrentUser,
    account_id: int | None = None,
    month: str | None = Query(None, description="YYYY-MM"),
    category_id: int | None = Query(None, description="Main category or subcategory"),
    uncategorized: bool = False,
    ai_review: bool = Query(False, description="Only AI assignments and suggestions nobody has reviewed yet"),
    no_suggestion: bool = Query(False, description="Only transactions without a category suggestion"),
    no_order_suggestion: bool = Query(False, description="Hide transactions with a suggested merchant order"),
    q: str | None = Query(
        None,
        description="Search in payee, purpose, custom name, note, share descriptions, receipt items "
        "and the merchant of a linked PayPal payment",
    ),
    hide_transfers: bool = Query(False, description="Hide transactions in transfer categories"),
    direction: Literal["in", "out"] | None = Query(
        None, description="Filter by the sign of the amount: money in (positive) or money out (negative)"
    ),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    filters = TransactionFilters(
        account_id=account_id,
        month=month,
        category_id=category_id,
        uncategorized=uncategorized,
        ai_review=ai_review,
        no_suggestion=no_suggestion,
        no_order_suggestion=no_order_suggestion,
        q=q,
        hide_transfers=hide_transfers,
    )
    query, share_filters = filtered_query(visible_account_ids(user), filters)
    # Summed before the direction filter, so both sums stay available while one direction is selected.
    sum_in, sum_out = direction_sums(db, query, share_filters)
    if direction == "in":
        query = query.where(Transaction.amount > 0)
    elif direction == "out":
        query = query.where(Transaction.amount < 0)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.options(selectinload(Transaction.splits))
        .order_by(Transaction.booking_date.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    out = [TransactionOut.model_validate(t) for t in items]
    attach_links(db, out)
    return TransactionPage(items=out, total=total, sum_in=sum_in, sum_out=sum_out)


@router.post("", response_model=TransactionOut, status_code=201)
def create_transaction(data: TransactionIn, db: DB, user: CurrentUser):
    """Records a transaction by hand, e.g. a cash payment."""
    household_id = user.household_id
    category = None if data.category_id is None else get_category(db, user, data.category_id)
    account_id = data.account_id
    account = get_cash_account(db, user) if account_id is None else get_visible_account(db, user, account_id)
    t = Transaction(
        account_id=account.id,
        booking_date=data.booking_date,
        amount=data.amount,
        currency=account.currency,
        payee=data.payee,
        booking_text="",
        purpose="",
        note=data.note,
        is_manual=True,
        # Random: two identical purchases on one day are legitimate
        dedup_hash=f"manual:{uuid4().hex}",
    )
    if category is not None:
        assign(t, category.id, CategorySource.manual)
    db.add(t)
    db.flush()
    if category is not None:
        ai.retrain_after_commit(db, household_id)
    else:
        apply_rules(db, household_id, [t])
        ai.categorize_with_follow_up(db, household_id, [t])
    db.commit()
    db.refresh(t)
    return TransactionOut.model_validate(t)


@router.get("/{transaction_id}", response_model=TransactionDetail)
def get_transaction_detail(transaction_id: int, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    detail = TransactionDetail.model_validate(t)
    detail.rule = rule_out(db, t.rule) if t.rule is not None else None
    attach_links(db, [detail])
    return detail


@router.patch("/{transaction_id}", response_model=TransactionPatchOut)
def update_transaction(transaction_id: int, data: TransactionPatch, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    fields = data.model_fields_set
    if data.amount is not None:
        splits.lock(db, t)  # no shares may be saved while the amount changes
    manual_only = (data.booking_date, data.amount, data.payee, data.account_id)
    if not t.is_manual and any(value is not None for value in manual_only):
        raise http_error(status.HTTP_400_BAD_REQUEST, "transactions.not_manual")
    new_amount = data.amount if data.amount != t.amount else None
    # A category sent along removes the shares, then the amount is free to change
    if new_amount is not None and t.category_source == CategorySource.split and "category_id" not in fields:
        raise http_error(status.HTTP_400_BAD_REQUEST, "splits.amount_locked")
    if t.is_manual and "account_id" in fields:
        # As when creating: null is the cash account, created if there is none
        account_id = data.account_id
        account = get_cash_account(db, user) if account_id is None else get_visible_account(db, user, account_id)
        t.account_id, t.currency = account.id, account.currency
    if data.booking_date is not None:
        t.booking_date = data.booking_date
    if new_amount is not None:
        # The items of receipts are signed like the transaction
        if (new_amount < 0) != (t.amount < 0):
            flip_receipt_signs(db, t.id)
        t.amount = new_amount
    if data.payee is not None:
        t.payee = data.payee
    if data.note is not None:
        t.note = data.note
    if "custom_name" in fields:
        # Empty or whitespace-only clears the name; never part of the dedup hash
        t.custom_name = (data.custom_name or "").strip() or None
    if data.budget_shift is not None:
        t.budget_shift = None if data.budget_shift == "auto" else BudgetShift(data.budget_shift)
    rule_result: RuleOut | None = None
    other_changed = 0

    if "category_id" in fields:
        household_id = user.household_id
        if data.category_id is None:
            was_manual = t.category_source == CategorySource.manual
            t.splits = []
            unassign(t)
            clear_suggestion(t)
            if was_manual:
                ai.retrain_after_commit(db, household_id)
        else:
            category = get_category(db, user, data.category_id)
            # Every correction or confirmation is a training example for the AI, so this retrains
            splits.assign_manual(db, household_id, t, category.id)

            if data.create_rule:
                pattern = (data.rule_pattern or t.payee).strip()
                if not pattern:
                    raise http_error(status.HTTP_400_BAD_REQUEST, "transactions.no_payee_for_rule")
                rule = Rule(
                    household_id=user.household_id,
                    category_id=category.id,
                    field=RuleField.payee,
                    match_type=RuleMatch.contains,
                    pattern=pattern,
                    created_by=user.id,
                )
                db.add(rule)
                db.flush()
                if data.apply_rule:
                    others = [x for x in household_transactions(db, user) if x.id != t.id]
                    other_changed = apply_rules(db, user.household_id, others)
                db.commit()
                rule_result = rule_out(db, rule)

    db.commit()
    db.refresh(t)
    return TransactionPatchOut(transaction=transaction_out(db, t), rule=rule_result, other_changed=other_changed)


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    # An imported transaction would come back with the next sync
    if not t.is_manual:
        raise http_error(status.HTTP_400_BAD_REQUEST, "transactions.not_manual")
    if t.category_source == CategorySource.manual:
        household_id = user.household_id
        ai.retrain_after_commit(db, household_id)
    db.delete(t)
    db.commit()
