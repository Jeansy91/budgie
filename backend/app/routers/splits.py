from fastapi import APIRouter

from .. import splits
from ..deps import DB, CurrentUser, get_transaction
from ..i18n import http_error
from ..schemas import SplitsIn, TransactionOut
from ..serializers import transaction_out

router = APIRouter(prefix="/transactions", tags=["splits"])


@router.put("/{transaction_id}/splits", response_model=TransactionOut)
def set_splits(transaction_id: int, data: SplitsIn, db: DB, user: CurrentUser):
    """Splits the transaction into shares with their own categories (at least two, adding up exactly)."""
    t = get_transaction(db, user, transaction_id)
    shares = []
    for s in data.splits:
        if s.category_id is None:
            raise http_error(400, "splits.no_category")
        shares.append(splits.Share(s.category_id, s.amount, s.description.replace("\x00", "").strip()))
    splits.check_categories(db, user.household_id, {s.category_id for s in shares})
    splits.lock(db, t)
    splits.set_shares(db, user.household_id, t, shares)
    db.commit()
    return transaction_out(db, t)


@router.delete("/{transaction_id}/splits", response_model=TransactionOut)
def remove_splits(transaction_id: int, db: DB, user: CurrentUser):
    """Removes the shares; rules and the AI categorize the transaction again."""
    t = get_transaction(db, user, transaction_id)
    splits.lock(db, t)
    splits.clear(db, user.household_id, t)
    db.commit()
    return transaction_out(db, t)
