from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Query, status
from sqlalchemy import SQLColumnExpression, case, exists, func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from .. import splits
from ..ai import service as ai
from ..deps import DB, CurrentUser, get_visible_account, visible_account_ids
from ..i18n import http_error
from ..models import (
    BudgetShift,
    Category,
    CategoryKind,
    CategorySource,
    MerchantOrder,
    OrderLinkStatus,
    Receipt,
    ReceiptItem,
    Rule,
    RuleField,
    RuleMatch,
    Transaction,
    TransactionOrderLink,
    TransactionSplit,
    User,
)
from ..receipts.service import flip_receipt_signs, receipt_counts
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
from .accounts import get_cash_account
from .categories import get_category
from .rules import household_transactions, rule_out

router = APIRouter(prefix="/transactions", tags=["transactions"])


def month_bounds(month: str) -> tuple[date, date]:
    try:
        year, mon = (int(x) for x in month.split("-"))
        start = date(year, mon, 1)
    except ValueError:
        raise http_error(status.HTTP_400_BAD_REQUEST, "transactions.bad_month") from None
    end = date(year + (mon == 12), mon % 12 + 1, 1)
    return start, end


def get_transaction(db: DB, user: User, transaction_id: int) -> Transaction:
    t = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.account_id.in_(visible_account_ids(user))
        )
    )
    if t is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "transactions.not_found")
    return t


def order_links(db: Session, transaction_ids: list[int]) -> dict[int, str]:
    """ "confirmed" or "suggested" per transaction that has a merchant order link (one aggregated query)."""
    if not transaction_ids:
        return {}
    rows = db.execute(
        select(
            TransactionOrderLink.transaction_id,
            func.bool_or(TransactionOrderLink.status == OrderLinkStatus.confirmed),
        )
        .where(
            TransactionOrderLink.transaction_id.in_(transaction_ids),
            TransactionOrderLink.status != OrderLinkStatus.rejected,
        )
        .group_by(TransactionOrderLink.transaction_id)
    )
    return {tid: "confirmed" if confirmed else "suggested" for tid, confirmed in rows}


def attach_links(db: Session, out: list[TransactionOut]) -> None:
    """Sets order_link, linked_merchant (the real merchant behind PayPal) and receipt_count, in three queries."""
    links = order_links(db, [o.id for o in out])
    confirmed = [tid for tid, state in links.items() if state == "confirmed"]
    merchants = ai.counterparties(db, confirmed) if confirmed else {}
    receipts = receipt_counts(db, [o.id for o in out])
    for o in out:
        o.receipt_count = receipts.get(o.id, 0)
        o.order_link = links.get(o.id)  # type: ignore[assignment]
        o.linked_merchant = merchants.get(o.id)


def transaction_out(db: Session, t: Transaction) -> TransactionOut:
    out = TransactionOut.model_validate(t)
    attach_links(db, [out])
    return out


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
    query = select(Transaction).where(Transaction.account_id.in_(visible_account_ids(user)))
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    # Which shares of a split transaction the category filters ask for
    share_filters = []
    if month:
        start, end = month_bounds(month)
        # Filter by budget month so the list matches the overview
        query = query.where(Transaction.budget_date >= start, Transaction.budget_date < end)
    if category_id is not None:
        wanted = select(Category.id).where(or_(Category.id == category_id, Category.parent_id == category_id))
        share_filters.append(TransactionSplit.category_id.in_(wanted))
        query = query.where(or_(Transaction.category_id.in_(wanted), splits.has_share(share_filters[-1])))
    if uncategorized:
        share_filters.append(TransactionSplit.category_id.is_(None))
        query = query.where(or_(Transaction.category_id.is_(None), splits.has_share(share_filters[-1])))
    if ai_review:
        query = query.where(
            or_(
                Transaction.category_source.in_([CategorySource.model, CategorySource.llm]),
                Transaction.suggested_category_id.is_not(None),
            )
        )
    if no_suggestion:
        query = query.where(Transaction.suggested_category_id.is_(None))
    if no_order_suggestion:
        query = query.where(
            ~exists().where(
                TransactionOrderLink.transaction_id == Transaction.id,
                TransactionOrderLink.status == OrderLinkStatus.suggested,
            )
        )
    if hide_transfers:
        main = aliased(Category)
        transfer_ids = (
            select(Category.id)
            .outerjoin(main, main.id == Category.parent_id)
            .where(or_(Category.kind == CategoryKind.transfer, main.kind == CategoryKind.transfer))
        )
        # NULL-safe: uncategorized transactions stay visible. Split transactions are never hidden.
        query = query.where(
            or_(
                Transaction.category_id.is_(None),
                Transaction.category_id.not_in(transfer_ids),
                Transaction.category_source == CategorySource.split,
            )
        )
    if q:
        like = f"%{q.strip()}%"
        query = query.where(
            or_(
                Transaction.payee.ilike(like),
                Transaction.purpose.ilike(like),
                Transaction.custom_name.ilike(like),
                Transaction.note.ilike(like),
                splits.has_share(TransactionSplit.description.ilike(like)),
                exists().where(
                    Receipt.transaction_id == Transaction.id,
                    ReceiptItem.receipt_id == Receipt.id,
                    ReceiptItem.name.ilike(like),
                ),
                exists().where(
                    TransactionOrderLink.transaction_id == Transaction.id,
                    TransactionOrderLink.status == OrderLinkStatus.confirmed,
                    TransactionOrderLink.order_id == MerchantOrder.id,
                    MerchantOrder.counterparty.ilike(like),
                ),
            )
        )
    # Summed before the direction filter, so both sums stay available while one direction is selected.
    # With a category filter, a split transaction counts only with the shares it asks for, like in the
    # overview. The sign of the whole transaction decides between in and out, like the direction filter.
    counted: SQLColumnExpression[Decimal] = Transaction.amount
    if share_filters:
        part = (
            select(func.coalesce(func.sum(TransactionSplit.amount), 0))
            .where(TransactionSplit.transaction_id == Transaction.id, or_(*share_filters))
            .correlate(Transaction)
            .scalar_subquery()
        )
        counted = case((Transaction.category_source == CategorySource.split, part), else_=Transaction.amount)
    matches = query.with_only_columns(Transaction.amount, counted.label("counted")).subquery()
    sum_in, sum_out = db.execute(
        select(
            func.coalesce(func.sum(matches.c.counted).filter(matches.c.amount > 0), 0),
            func.coalesce(func.sum(matches.c.counted).filter(matches.c.amount < 0), 0),
        )
    ).one()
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
        t.category_id, t.category_source = category.id, CategorySource.manual
    db.add(t)
    db.flush()
    if category is not None:
        ai.after_commit(db, lambda: ai.schedule_retrain(household_id))
    else:
        apply_rules(db, household_id, [t])
        result = ai.categorize(db, household_id, [t])
        if result.unsure_ids:
            ids = result.unsure_ids
            ai.after_commit(db, lambda: ai.schedule_llm(household_id, ids))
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
        t.splits = []  # a single category replaces the shares
        was_manual = t.category_source == CategorySource.manual
        household_id = user.household_id
        t.category_confidence = None
        t.suggested_category_id, t.suggestion_confidence = None, None
        if data.category_id is None:
            t.category_id, t.category_source, t.rule_id = None, None, None
            if was_manual:
                ai.after_commit(db, lambda: ai.schedule_retrain(household_id))
        else:
            category = get_category(db, user, data.category_id)
            t.category_id, t.category_source, t.rule_id = category.id, CategorySource.manual, None
            # Every correction or confirmation is a training example for the AI
            ai.after_commit(db, lambda: ai.schedule_retrain(household_id))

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
        ai.after_commit(db, lambda: ai.schedule_retrain(household_id))
    db.delete(t)
    db.commit()
