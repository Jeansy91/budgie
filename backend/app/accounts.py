"""Finding and creating accounts by IBAN, shared by the CSV import and the FinTS sync.

The lookup ignores who may see the account: the caller decides what to do then. Nothing here commits.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Account, User


def find_by_iban(db: Session, household_id: int, iban: str) -> Account | None:
    return db.scalar(select(Account).where(Account.household_id == household_id, Account.iban == iban))


def create_with_iban(
    db: Session, user: User, *, iban: str, name: str, bank: str, bank_connection_id: int | None = None
) -> Account:
    """A new account of the user's household with the user as its member."""
    account = Account(
        household_id=user.household_id,
        name=name,
        iban=iban,
        bank=bank,
        bank_connection_id=bank_connection_id,
        members=[user],
    )
    db.add(account)
    db.flush()
    return account
