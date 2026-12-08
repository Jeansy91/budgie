"""Merchant accounts, imported orders and links to transactions

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-08 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0012'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'merchant_accounts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('household_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('match_pattern', sa.String(length=255), nullable=False),
        sa.Column('last_import_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_merchant_accounts_household_id', 'merchant_accounts', ['household_id'])
    op.create_table(
        'merchant_orders',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('merchant_account_id', sa.Integer(), nullable=False),
        sa.Column('order_number', sa.String(length=40), nullable=False),
        sa.Column('order_date', sa.Date(), nullable=False),
        sa.Column('total', sa.Numeric(12, 2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('status', sa.String(length=100), nullable=False),
        sa.Column('payment_method', sa.String(length=100), nullable=False),
        sa.Column('refunded', sa.Numeric(12, 2), nullable=True),
        sa.ForeignKeyConstraint(['merchant_account_id'], ['merchant_accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('merchant_account_id', 'order_number'),
    )
    op.create_index('ix_merchant_orders_merchant_account_id', 'merchant_orders', ['merchant_account_id'])
    op.create_table(
        'merchant_order_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('asin', sa.String(length=20), nullable=True),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=True),
        sa.Column('ship_date', sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(['order_id'], ['merchant_orders.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_merchant_order_items_order_id', 'merchant_order_items', ['order_id'])
    method = postgresql.ENUM('order_number', 'amount', 'manual', name='order_link_method', create_type=False)
    status = postgresql.ENUM('confirmed', 'suggested', 'rejected', name='order_link_status', create_type=False)
    method.create(op.get_bind(), checkfirst=True)
    status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'transaction_order_links',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transaction_id', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column('method', method, nullable=False),
        sa.Column('status', status, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['transaction_id'], ['transactions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['order_id'], ['merchant_orders.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('transaction_id', 'order_id'),
    )
    op.create_index('ix_transaction_order_links_transaction_id', 'transaction_order_links', ['transaction_id'])
    op.create_index('ix_transaction_order_links_order_id', 'transaction_order_links', ['order_id'])


def downgrade() -> None:
    op.drop_table('transaction_order_links')
    op.drop_table('merchant_order_items')
    op.drop_table('merchant_orders')
    op.drop_table('merchant_accounts')
    op.execute('DROP TYPE order_link_status')
    op.execute('DROP TYPE order_link_method')
