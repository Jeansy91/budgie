"""PayPal payments: merchant name and bank reference on merchant orders

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-09 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0013'
down_revision: Union[str, Sequence[str], None] = '0012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('merchant_orders', sa.Column('counterparty', sa.String(length=200), nullable=True))
    op.add_column('merchant_orders', sa.Column('bank_reference', sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column('merchant_orders', 'bank_reference')
    op.drop_column('merchant_orders', 'counterparty')
