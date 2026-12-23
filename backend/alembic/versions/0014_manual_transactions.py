"""Manual transactions: transactions.is_manual and accounts.is_cash

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-22 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0014'
down_revision: Union[str, Sequence[str], None] = '0013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('accounts', sa.Column('is_cash', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column('transactions', sa.Column('is_manual', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column('transactions', 'is_manual')
    op.drop_column('accounts', 'is_cash')
