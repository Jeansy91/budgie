"""Query of the transaction list: the filters and the sums over all matches."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, SQLColumnExpression, case, exists, func, or_, select
from sqlalchemy.orm import Session, aliased

from . import splits
from .budget_month import month_bounds
from .models import (
    Category,
    CategoryKind,
    CategorySource,
    MerchantOrder,
    OrderLinkStatus,
    Receipt,
    ReceiptItem,
    Transaction,
    TransactionOrderLink,
    TransactionSplit,
)
from .text import like_pattern


@dataclass
class TransactionFilters:
    """The filters of the transaction list, except the direction (the sums ignore it)."""

    account_id: int | None
    month: str | None  # budget month, YYYY-MM
    category_id: int | None
    uncategorized: bool
    ai_review: bool
    no_suggestion: bool
    no_order_suggestion: bool
    q: str | None
    hide_transfers: bool


def filtered_query(
    visible_accounts: Any, filters: TransactionFilters
) -> tuple[Select[Transaction], list[ColumnElement[bool]]]:
    """The matching transactions of the visible accounts, and the share filters.

    The share filters say which shares of a split transaction the category filters ask for.
    """
    query = select(Transaction).where(Transaction.account_id.in_(visible_accounts))
    if filters.account_id is not None:
        query = query.where(Transaction.account_id == filters.account_id)
    # Which shares of a split transaction the category filters ask for
    share_filters: list[ColumnElement[bool]] = []
    if filters.month:
        start, end = month_bounds(filters.month)
        # Filter by budget month so the list matches the overview
        query = query.where(Transaction.budget_date >= start, Transaction.budget_date < end)
    if filters.category_id is not None:
        wanted = select(Category.id).where(
            or_(Category.id == filters.category_id, Category.parent_id == filters.category_id)
        )
        share_filters.append(TransactionSplit.category_id.in_(wanted))
        query = query.where(or_(Transaction.category_id.in_(wanted), splits.has_share(share_filters[-1])))
    if filters.uncategorized:
        share_filters.append(TransactionSplit.category_id.is_(None))
        query = query.where(or_(Transaction.category_id.is_(None), splits.has_share(share_filters[-1])))
    if filters.ai_review:
        query = query.where(
            or_(
                Transaction.category_source.in_([CategorySource.model, CategorySource.llm]),
                Transaction.suggested_category_id.is_not(None),
            )
        )
    if filters.no_suggestion:
        query = query.where(Transaction.suggested_category_id.is_(None))
    if filters.no_order_suggestion:
        query = query.where(
            ~exists().where(
                TransactionOrderLink.transaction_id == Transaction.id,
                TransactionOrderLink.status == OrderLinkStatus.suggested,
            )
        )
    if filters.hide_transfers:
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
    if filters.q:
        like = like_pattern(filters.q)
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
    return query, share_filters


def direction_sums(
    db: Session, query: Select[Transaction], share_filters: list[ColumnElement[bool]]
) -> tuple[Decimal, Decimal]:
    """Money in and money out of all transactions matching `query`, which must not filter by direction."""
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
    return sum_in, sum_out
