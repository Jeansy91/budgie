from fastapi import APIRouter, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from .. import categories as tree
from .. import splits
from ..budget_month import recompute
from ..deps import DB, CurrentUser
from ..i18n import category_name, http_error
from ..models import Category, Transaction, User
from ..schemas import CategoryIn, CategoryMerge, CategoryOut, CategoryPatch

router = APIRouter(prefix="/categories", tags=["categories"])


def get_category(db: DB, user: User, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None or category.household_id != user.household_id:
        raise http_error(status.HTTP_404_NOT_FOUND, "categories.not_found")
    return category


@router.get("", response_model=list[CategoryOut])
def list_categories(db: DB, user: CurrentUser):
    """Categories as a tree: main categories with their subcategories."""
    return db.scalars(
        select(Category)
        .where(Category.household_id == user.household_id, Category.parent_id.is_(None))
        .options(selectinload(Category.children))
        .order_by(Category.sort_order, Category.name)
    ).all()


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(data: CategoryIn, db: DB, user: CurrentUser):
    kind = data.kind
    siblings = select(Category.sort_order).where(Category.household_id == user.household_id)
    if data.parent_id is not None:
        parent = get_category(db, user, data.parent_id)
        if parent.parent_id is not None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "categories.two_levels")
        kind = parent.kind  # Subcategories inherit the kind of their main category
        siblings = siblings.where(Category.parent_id == parent.id)
    else:
        siblings = siblings.where(Category.parent_id.is_(None))
    last = max(db.scalars(siblings).all(), default=-1)
    category = Category(
        household_id=user.household_id, parent_id=data.parent_id, name=data.name, kind=kind, sort_order=last + 1
    )
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise http_error(status.HTTP_409_CONFLICT, "categories.exists") from None
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryPatch, db: DB, user: CurrentUser):
    category = get_category(db, user, category_id)
    household_id = user.household_id
    # The UI shows default categories translated; only a real change of the name counts
    if data.name is not None and data.name != category_name(category):
        category.name = data.name
        category.default_key = None  # now the user's own name, never translated
    moved = False
    if data.parent_id is not None and data.parent_id != category.parent_id:
        if category.parent_id is None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "categories.move_main")
        # A rename in the same request must not hit the unique constraint under the old main category
        with db.no_autoflush:
            tree.move(db, category, get_category(db, user, data.parent_id))
        moved = True
    if data.sort_order is not None:
        category.sort_order = data.sort_order
    if data.kind is not None:
        if category.parent_id is not None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "categories.kind_on_main")
        category.kind = data.kind
        for child in category.children:
            child.kind = data.kind
    try:
        if moved:
            tree.apply_changes(db, household_id)
        elif data.kind is not None:
            db.flush()
            recompute(db, household_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise http_error(status.HTTP_409_CONFLICT, "categories.exists") from None
    return category


@router.post("/{category_id}/merge", response_model=CategoryOut)
def merge_category(category_id: int, data: CategoryMerge, db: DB, user: CurrentUser):
    """Merges the category into the target category, which is returned. The category itself is deleted."""
    source = get_category(db, user, category_id)
    target = get_category(db, user, data.target_id)
    household_id = user.household_id
    try:
        tree.merge(db, source, target)
        tree.apply_changes(db, household_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise http_error(status.HTTP_409_CONFLICT, "categories.exists") from None
    return target


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, db: DB, user: CurrentUser):
    """Deletes the category with its subcategories and rules. Its transactions become uncategorized."""
    category = get_category(db, user, category_id)
    ids = [category.id, *(c.id for c in category.children)]
    # Split transactions keep their other shares, so they are handled first
    splits.release_categories(db, ids)
    db.execute(
        update(Transaction)
        .where(Transaction.category_id.in_(ids))
        .values(category_id=None, category_source=None, rule_id=None)
    )
    db.delete(category)
    db.commit()
