"""Moving, merging and deleting categories.

Moving and merging keep what users have built up: transactions, rules and AI
suggestions stay assigned, and a category that counted as salary still does.
Nothing here commits, so everything happens in one database transaction; after
`move` or `merge` the caller finishes with `apply_changes` and a commit.
"""

from __future__ import annotations

from fastapi import status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from . import budgets, splits
from .ai import service as ai
from .budget_month import recompute
from .i18n import category_name, http_error
from .models import BudgetSettings, Category, ReceiptItem, Rule, Transaction, TransactionSplit


def _same_name(a: Category, b: Category) -> bool:
    """Would users (or the unique constraint) see two siblings with these names as the same?"""
    return a.name == b.name or category_name(a).casefold() == category_name(b).casefold()


def _subcategories(db: Session, main: Category) -> list[Category]:
    return list(
        db.scalars(select(Category).where(Category.parent_id == main.id).order_by(Category.sort_order, Category.id))
    )


def _next_sort_order(db: Session, main: Category) -> int:
    last = db.scalar(select(func.max(Category.sort_order)).where(Category.parent_id == main.id))
    return 0 if last is None else last + 1


class _SalaryCategories:
    """The salary categories of the household's budget month settings, if it has any.

    A category counts as salary if its own ID or the ID of its main category is listed.
    """

    def __init__(self, db: Session, household_id: int):
        self.settings = db.get(BudgetSettings, household_id)
        self.ids = set(self.settings.salary_category_ids or []) if self.settings else set()

    def includes(self, category: Category) -> bool:
        return category.id in self.ids or category.parent_id in self.ids

    def save(self) -> None:
        if self.settings is not None:
            # A new list: changes inside an ARRAY column are not tracked
            self.settings.salary_category_ids = sorted(self.ids)


def _attach(category: Category, main: Category, sort_order: int, salary: _SalaryCategories) -> None:
    was_salary = salary.includes(category)
    category.parent_id, category.kind, category.sort_order = main.id, main.kind, sort_order
    if was_salary and not salary.includes(category):
        salary.ids.add(category.id)


def move(db: Session, category: Category, main: Category) -> None:
    """Moves a subcategory under another main category."""
    if main.parent_id is not None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "categories.two_levels")
    if any(_same_name(category, sibling) for sibling in _subcategories(db, main)):
        raise http_error(status.HTTP_409_CONFLICT, "categories.move_conflict", main=category_name(main))
    salary = _SalaryCategories(db, category.household_id)
    _attach(category, main, _next_sort_order(db, main), salary)
    salary.save()


def _reassign(db: Session, source: Category, target: Category) -> None:
    """Points everything that refers to `source` to `target`. How it was assigned stays unchanged."""
    db.execute(update(Transaction).where(Transaction.category_id == source.id).values(category_id=target.id))
    db.execute(
        update(Transaction)
        .where(Transaction.suggested_category_id == source.id)
        .values(suggested_category_id=target.id)
    )
    db.execute(update(Rule).where(Rule.category_id == source.id).values(category_id=target.id))
    for model in (TransactionSplit, ReceiptItem):
        db.execute(update(model).where(model.category_id == source.id).values(category_id=target.id))
    budgets.merge(db, source, target)


def _merge_leaf(db: Session, source: Category, target: Category, salary: _SalaryCategories) -> None:
    _reassign(db, source, target)
    if salary.includes(source) and not salary.includes(target):
        salary.ids.add(target.id)
    salary.ids.discard(source.id)


def merge(db: Session, source: Category, target: Category) -> None:
    """Merges `source` into `target` and deletes `source`.

    Both are subcategories or both are main categories. For main categories, the
    subcategories move along; those with the same name as one of the target's are
    merged into it.
    """
    if source.id == target.id:
        raise http_error(status.HTTP_400_BAD_REQUEST, "categories.merge_self")
    if (source.parent_id is None) != (target.parent_id is None):
        raise http_error(status.HTTP_400_BAD_REQUEST, "categories.merge_levels")
    salary = _SalaryCategories(db, source.household_id)
    obsolete = [source.id]
    if source.parent_id is not None:
        _merge_leaf(db, source, target, salary)
    else:
        existing = _subcategories(db, target)
        sort_order = _next_sort_order(db, target)
        for child in _subcategories(db, source):
            match = next((c for c in existing if _same_name(child, c)), None)
            if match is None:
                _attach(child, target, sort_order, salary)
                sort_order += 1
            else:
                _merge_leaf(db, child, match, salary)
                obsolete.append(child.id)
        # Not `_merge_leaf`: listing the target main category would turn all its subcategories into salary
        _reassign(db, source, target)
        salary.ids.discard(source.id)
    salary.save()
    # Everything must have left the old categories before they go: deleting cascades to
    # subcategories and rules. A plain DELETE, so the ORM does not cascade to loaded children.
    db.flush()
    db.execute(delete(Category).where(Category.id.in_(obsolete)))


def remove(db: Session, category: Category) -> None:
    """Deletes the category with its subcategories. Its transactions become uncategorized."""
    household_id = category.household_id
    ids = [category.id, *(c.id for c in category.children)]
    salary = _SalaryCategories(db, household_id)
    salary.ids.difference_update(ids)
    salary.save()
    # Split transactions keep their other shares, so they are handled first
    splits.release_categories(db, ids)
    db.execute(
        update(Transaction)
        .where(Transaction.category_id.in_(ids))
        .values(category_id=None, category_source=None, rule_id=None, category_confidence=None)
    )
    # The foreign key would only clear the suggested category, not its confidence
    db.execute(
        update(Transaction)
        .where(Transaction.suggested_category_id.in_(ids))
        .values(suggested_category_id=None, suggestion_confidence=None)
    )
    db.delete(category)
    db.flush()
    db.expire_all()  # bulk-updated rows are stale
    recompute(db, household_id)


def apply_changes(db: Session, household_id: int) -> None:
    """Brings everything derived from the category tree up to date after `move` or `merge`."""
    db.flush()
    db.expire_all()  # children collections and bulk-updated rows are stale
    recompute(db, household_id)  # kinds and salary categories may have changed
    # Class IDs and labels of the classifier changed
    ai.retrain_after_commit(db, household_id)
