"""Budgets can be monthly or yearly

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-31 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0020'
down_revision: Union[str, Sequence[str], None] = '0019'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    period = sa.Enum('month', 'year', name='budget_period')
    period.create(op.get_bind())
    op.add_column('budgets', sa.Column('period', period, server_default='month', nullable=False))


def downgrade() -> None:
    # A yearly amount would be wrong as a monthly one: the budget ends there instead
    op.execute("UPDATE budgets SET amount = NULL WHERE period = 'year'")
    op.drop_column('budgets', 'period')
    op.execute("DROP TYPE budget_period")
