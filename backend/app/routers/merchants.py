"""Merchant accounts (Amazon, PayPal): order import and linking of orders to transactions."""

import re
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..deps import DB, CurrentUser, visible_account_ids
from ..i18n import http_error, size_text
from ..merchants import amazon, paypal
from ..merchants.categorize import categorize_linked
from ..merchants.common import FileTooLargeError, UnknownFormatError
from ..merchants.matching import match
from ..merchants.review import conflicting_link_ids, open_orders, search_transactions, suggested_links
from ..merchants.store import store_export
from ..models import (
    MerchantAccount,
    MerchantOrder,
    MerchantOrderItem,
    OrderLinkMethod,
    OrderLinkStatus,
    Transaction,
    TransactionOrderLink,
    User,
)
from ..schemas import (
    LinkedOrderOut,
    MerchantAccountIn,
    MerchantAccountOut,
    MerchantAccountPatch,
    MerchantImportOut,
    MerchantOrderItemOut,
    MerchantOrderSummaryOut,
    MerchantReviewOut,
    ReviewConfirmIn,
    ReviewConfirmOut,
    ReviewOpenOrderOut,
    ReviewSuggestionOut,
    TransactionBriefOut,
    TransactionOrderIn,
    TransactionOrderLinkOut,
)
from .transactions import get_transaction

router = APIRouter(tags=["merchants"])

DEFAULT_PATTERNS = {"amazon": "amazon|amzn", "paypal": "paypal"}
DEFAULT_NAMES = {"amazon": "Amazon", "paypal": "PayPal"}
PARSERS = {"amazon": amazon.parse_export, "paypal": paypal.parse_export}


def _check_pattern(pattern: str) -> None:
    try:
        re.compile(pattern)
    except re.error as e:
        raise http_error(status.HTTP_400_BAD_REQUEST, "merchants.invalid_pattern", error=str(e)) from None


def _too_large(limit: int):
    return http_error(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "import.too_large", limit=size_text(limit))


def _get_merchant(db: Session, user: User, merchant_id: int) -> MerchantAccount:
    merchant = db.scalar(
        select(MerchantAccount).where(
            MerchantAccount.id == merchant_id, MerchantAccount.household_id == user.household_id
        )
    )
    if merchant is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "merchants.not_found")
    return merchant


def _merchant_out(db: Session, user: User, merchants: list[MerchantAccount]) -> list[MerchantAccountOut]:
    ids = [m.id for m in merchants]
    orders = {
        row[0]: row[1:]
        for row in db.execute(
            select(
                MerchantOrder.merchant_account_id,
                func.count(),
                func.min(MerchantOrder.order_date),
                func.max(MerchantOrder.order_date),
            )
            .where(MerchantOrder.merchant_account_id.in_(ids))
            .group_by(MerchantOrder.merchant_account_id)
        )
    }
    counts: dict[tuple[int, OrderLinkStatus], int] = {
        (merchant_id, link_status): n
        for merchant_id, link_status, n in db.execute(
            select(MerchantOrder.merchant_account_id, TransactionOrderLink.status, func.count())
            .join(MerchantOrder, MerchantOrder.id == TransactionOrderLink.order_id)
            .join(Transaction, Transaction.id == TransactionOrderLink.transaction_id)
            .where(
                MerchantOrder.merchant_account_id.in_(ids),
                # Open suggestions only count where the user can see (and so answer) them
                or_(
                    TransactionOrderLink.status != OrderLinkStatus.suggested,
                    Transaction.account_id.in_(visible_account_ids(user)),
                ),
            )
            .group_by(MerchantOrder.merchant_account_id, TransactionOrderLink.status)
        )
    }
    out = []
    for m in merchants:
        n, first, last = orders.get(m.id, (0, None, None))
        out.append(
            MerchantAccountOut(
                id=m.id,
                kind=m.kind,
                name=m.name,
                match_pattern=m.match_pattern,
                orders_count=n,
                linked_count=counts.get((m.id, OrderLinkStatus.confirmed), 0),
                suggested_count=counts.get((m.id, OrderLinkStatus.suggested), 0),
                last_import_at=m.last_import_at,
                first_order_date=first,
                last_order_date=last,
            )
        )
    return out


@router.get("/merchants", response_model=list[MerchantAccountOut])
def list_merchants(db: DB, user: CurrentUser):
    merchants = db.scalars(
        select(MerchantAccount).where(MerchantAccount.household_id == user.household_id).order_by(MerchantAccount.id)
    ).all()
    return _merchant_out(db, user, list(merchants))


@router.post("/merchants", response_model=MerchantAccountOut, status_code=201)
def create_merchant(data: MerchantAccountIn, db: DB, user: CurrentUser):
    pattern = (data.match_pattern or DEFAULT_PATTERNS[data.kind]).strip()
    _check_pattern(pattern)
    merchant = MerchantAccount(
        household_id=user.household_id,
        kind=data.kind,
        name=(data.name or "").strip() or DEFAULT_NAMES[data.kind],
        match_pattern=pattern,
    )
    db.add(merchant)
    db.commit()
    return _merchant_out(db, user, [merchant])[0]


@router.patch("/merchants/{merchant_id}", response_model=MerchantAccountOut)
def update_merchant(merchant_id: int, data: MerchantAccountPatch, db: DB, user: CurrentUser):
    merchant = _get_merchant(db, user, merchant_id)
    if data.name is not None and data.name.strip():
        merchant.name = data.name.strip()
    if data.match_pattern is not None and data.match_pattern.strip() != merchant.match_pattern:
        pattern = data.match_pattern.strip()
        _check_pattern(pattern)
        merchant.match_pattern = pattern
        db.flush()
        match(db, user.household_id)
    db.commit()
    return _merchant_out(db, user, [merchant])[0]


@router.delete("/merchants/{merchant_id}", status_code=204)
def delete_merchant(merchant_id: int, db: DB, user: CurrentUser):
    db.delete(_get_merchant(db, user, merchant_id))
    db.commit()


@router.post("/merchants/{merchant_id}/import", response_model=MerchantImportOut)
def import_orders(merchant_id: int, db: DB, user: CurrentUser, file: Annotated[UploadFile, File()]):
    # A plain function, so FastAPI runs it in the thread pool and parsing does not block the event loop
    merchant = _get_merchant(db, user, merchant_id)
    limit = get_settings().max_merchant_upload_bytes
    if (file.size or 0) > limit:
        raise _too_large(limit)
    try:
        # The upload is already spooled to a seekable temporary file; it is not read into memory as a whole
        parsed = PARSERS.get(merchant.kind, amazon.parse_export)(file.file)
    except FileTooLargeError as e:
        raise _too_large(e.limit) from None
    except UnknownFormatError:
        raise http_error(status.HTTP_400_BAD_REQUEST, f"merchants.unknown_format.{merchant.kind}") from None
    result = store_export(db, merchant, parsed)
    matched = match(db, user.household_id)
    categorize_linked(db, user.household_id, matched.confirmed_transaction_ids)
    db.commit()
    return MerchantImportOut(
        orders_total=result.orders_total,
        orders_new=result.orders_new,
        orders_updated=result.orders_updated,
        items=result.items,
        refunds=result.refunds,
        links_confirmed=matched.confirmed,
        links_suggested=matched.suggested,
    )


@router.get("/merchants/{merchant_id}/orders", response_model=list[MerchantOrderSummaryOut])
def list_orders(
    merchant_id: int,
    db: DB,
    user: CurrentUser,
    q: str | None = Query(None, description="Order number, merchant or item name"),
    amount: Decimal | None = Query(None, description="Order total"),
    limit: int = Query(50, ge=1, le=500),
):
    _get_merchant(db, user, merchant_id)
    query = select(MerchantOrder).where(MerchantOrder.merchant_account_id == merchant_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(
            or_(
                MerchantOrder.order_number.ilike(like),
                MerchantOrder.counterparty.ilike(like),
                exists().where(MerchantOrderItem.order_id == MerchantOrder.id, MerchantOrderItem.name.ilike(like)),
            )
        )
    if amount is not None:
        query = query.where(MerchantOrder.total == amount)
    orders = db.scalars(
        query.options(selectinload(MerchantOrder.items))
        .order_by(MerchantOrder.order_date.desc(), MerchantOrder.id.desc())
        .limit(limit)
    ).all()
    linked = set(
        db.scalars(
            select(TransactionOrderLink.order_id).where(
                TransactionOrderLink.order_id.in_([o.id for o in orders]),
                TransactionOrderLink.status == OrderLinkStatus.confirmed,
            )
        )
    )
    return [
        MerchantOrderSummaryOut(
            id=o.id,
            order_number=o.order_number,
            order_date=o.order_date,
            total=o.total,
            currency=o.currency,
            status=o.status,
            item_count=len(o.items),
            first_item=o.items[0].name if o.items else None,
            counterparty=o.counterparty,
            linked=o.id in linked,
        )
        for o in orders
    ]


# --- Links between transactions and orders --------------------------------


def _order_out(order: MerchantOrder) -> LinkedOrderOut:
    return LinkedOrderOut(
        id=order.id,
        merchant_id=order.merchant.id,
        merchant_name=order.merchant.name,
        merchant_kind=order.merchant.kind,
        order_number=order.order_number,
        order_date=order.order_date,
        total=order.total,
        currency=order.currency,
        status=order.status,
        payment_method=order.payment_method,
        refunded=order.refunded,
        counterparty=order.counterparty,
        items=[MerchantOrderItemOut.model_validate(i) for i in order.items],
    )


def _link_out(link: TransactionOrderLink) -> TransactionOrderLinkOut:
    return TransactionOrderLinkOut(
        link_id=link.id, status=link.status.value, method=link.method.value, order=_order_out(link.order)
    )


def _brief(row: tuple[Transaction, str]) -> TransactionBriefOut:
    t, account_name = row
    return TransactionBriefOut(
        id=t.id,
        booking_date=t.booking_date,
        amount=t.amount,
        currency=t.currency,
        payee=t.payee,
        purpose=t.purpose,
        custom_name=t.custom_name,
        account_name=account_name,
    )


def _link_options():
    return (
        selectinload(TransactionOrderLink.order).selectinload(MerchantOrder.items),
        selectinload(TransactionOrderLink.order).selectinload(MerchantOrder.merchant),
    )


def _get_link(db: Session, user: User, link_id: int) -> TransactionOrderLink:
    link = db.scalar(
        select(TransactionOrderLink)
        .join(Transaction, Transaction.id == TransactionOrderLink.transaction_id)
        .join(MerchantOrder, MerchantOrder.id == TransactionOrderLink.order_id)
        .join(MerchantAccount, MerchantAccount.id == MerchantOrder.merchant_account_id)
        .where(
            TransactionOrderLink.id == link_id,
            Transaction.account_id.in_(visible_account_ids(user)),
            MerchantAccount.household_id == user.household_id,
        )
        .options(*_link_options())
    )
    if link is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "merchants.link_not_found")
    return link


@router.get("/transactions/{transaction_id}/orders", response_model=list[TransactionOrderLinkOut])
def transaction_orders(transaction_id: int, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    links = db.scalars(
        select(TransactionOrderLink)
        .where(TransactionOrderLink.transaction_id == t.id, TransactionOrderLink.status != OrderLinkStatus.rejected)
        .options(*_link_options())
    ).all()
    # confirmed first, then by order date
    links = sorted(links, key=lambda x: (x.status != OrderLinkStatus.confirmed, x.order.order_date, x.id))
    return [_link_out(link) for link in links]


@router.post("/transactions/{transaction_id}/orders", response_model=TransactionOrderLinkOut, status_code=201)
def add_transaction_order(transaction_id: int, data: TransactionOrderIn, db: DB, user: CurrentUser):
    t = get_transaction(db, user, transaction_id)
    order = db.scalar(
        select(MerchantOrder)
        .join(MerchantAccount, MerchantAccount.id == MerchantOrder.merchant_account_id)
        .where(MerchantOrder.id == data.order_id, MerchantAccount.household_id == user.household_id)
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "merchants.order_not_found")
    link = db.scalar(
        select(TransactionOrderLink).where(
            TransactionOrderLink.transaction_id == t.id, TransactionOrderLink.order_id == order.id
        )
    )
    if link is None:
        link = TransactionOrderLink(transaction_id=t.id, order_id=order.id)
        db.add(link)
    link.method, link.status = OrderLinkMethod.manual, OrderLinkStatus.confirmed
    db.flush()
    categorize_linked(db, user.household_id, [t.id])
    db.commit()
    return _link_out(_get_link(db, user, link.id))


@router.post("/order-links/{link_id}/confirm", response_model=TransactionOrderLinkOut)
def confirm_link(link_id: int, db: DB, user: CurrentUser):
    link = _get_link(db, user, link_id)
    link.status = OrderLinkStatus.confirmed
    db.flush()
    categorize_linked(db, user.household_id, [link.transaction_id])
    db.commit()
    return _link_out(_get_link(db, user, link_id))


@router.delete("/order-links/{link_id}", status_code=204)
def reject_link(link_id: int, db: DB, user: CurrentUser):
    link = _get_link(db, user, link_id)
    link.status = OrderLinkStatus.rejected
    db.commit()


# --- Review after an import --------------------------------------------------


@router.get("/merchants/{merchant_id}/review", response_model=MerchantReviewOut)
def review(merchant_id: int, db: DB, user: CurrentUser):
    merchant = _get_merchant(db, user, merchant_id)
    accounts = visible_account_ids(user)
    suggestions = suggested_links(db, merchant.id, accounts)
    conflicts = conflicting_link_ids(suggestions)
    orders, orders_total = open_orders(db, merchant, accounts)
    return MerchantReviewOut(
        suggestions=[
            ReviewSuggestionOut(
                link_id=link.id,
                method=link.method.value,
                order=_order_out(link.order),
                transaction=_brief(row),
                conflict=link.id in conflicts,
            )
            for link, row in suggestions
        ],
        open_orders=[
            ReviewOpenOrderOut(order=_order_out(o.order), candidates=[_brief(c) for c in o.candidates]) for o in orders
        ],
        suggestions_count=len(suggestions),
        open_orders_count=orders_total,
    )


@router.post("/merchants/{merchant_id}/review/confirm", response_model=ReviewConfirmOut)
def confirm_suggestions(merchant_id: int, data: ReviewConfirmIn, db: DB, user: CurrentUser):
    merchant = _get_merchant(db, user, merchant_id)
    wanted = set(data.link_ids or [])
    suggestions = suggested_links(db, merchant.id, visible_account_ids(user))
    if wanted:
        links = [link for link, _ in suggestions if link.id in wanted]
        skipped = 0
    else:
        # Without ids only the unambiguous ones: the user decides between competing suggestions
        conflicts = conflicting_link_ids(suggestions)
        links = [link for link, _ in suggestions if link.id not in conflicts]
        skipped = len(suggestions) - len(links)
    for link in links:
        link.status = OrderLinkStatus.confirmed
    db.flush()
    categorize_linked(db, user.household_id, {link.transaction_id for link in links})
    db.commit()
    return ReviewConfirmOut(confirmed=len(links), skipped=skipped)


@router.get("/merchants/{merchant_id}/orders/{order_id}/transactions", response_model=list[TransactionBriefOut])
def order_transactions(
    merchant_id: int,
    order_id: int,
    db: DB,
    user: CurrentUser,
    q: str | None = Query(None, description="Payee, purpose or custom name"),
    limit: int = Query(20, ge=1, le=100),
):
    _get_merchant(db, user, merchant_id)
    order = db.scalar(
        select(MerchantOrder)
        .where(MerchantOrder.id == order_id, MerchantOrder.merchant_account_id == merchant_id)
        .options(selectinload(MerchantOrder.items), selectinload(MerchantOrder.merchant))
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "merchants.order_not_found")
    return [_brief(row) for row in search_transactions(db, order, visible_account_ids(user), q, limit)]
