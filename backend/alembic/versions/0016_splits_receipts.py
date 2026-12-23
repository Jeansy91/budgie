"""Split transactions and receipts attached to transactions

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-23 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0016'
down_revision: Union[str, Sequence[str], None] = '0015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ADD VALUE cannot run inside a transaction block on older PostgreSQL versions
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE category_source ADD VALUE IF NOT EXISTS 'split'")
    op.create_table(
        'transaction_splits',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transaction_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=True),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(['transaction_id'], ['transactions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_transaction_splits_transaction_id', 'transaction_splits', ['transaction_id'])
    op.create_index('ix_transaction_splits_category_id', 'transaction_splits', ['category_id'])
    op.create_table(
        'receipts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transaction_id', sa.Integer(), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('content_type', sa.String(length=50), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column(
            'status', sa.Enum('parsed', 'no_text', 'unreadable', 'image', name='receipt_status'), nullable=False
        ),
        sa.Column('merchant', sa.String(length=100), nullable=True),
        sa.Column('receipt_date', sa.Date(), nullable=True),
        sa.Column('total', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('applied', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(['transaction_id'], ['transactions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_receipts_transaction_id', 'receipts', ['transaction_id'])
    op.create_table(
        'receipt_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('receipt_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('name_key', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['receipt_id'], ['receipts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_receipt_items_receipt_id', 'receipt_items', ['receipt_id'])
    op.create_index('ix_receipt_items_name_key', 'receipt_items', ['name_key'])
    op.create_index('ix_receipt_items_category_id', 'receipt_items', ['category_id'])


def downgrade() -> None:
    op.drop_table('receipt_items')
    op.drop_table('receipts')
    op.execute("DROP TYPE receipt_status")
    op.drop_table('transaction_splits')
    # PostgreSQL cannot remove an enum value: rebuild the type without it
    op.execute("UPDATE transactions SET category_source = NULL, category_id = NULL WHERE category_source = 'split'")
    op.execute("ALTER TYPE category_source RENAME TO category_source_old")
    op.execute("CREATE TYPE category_source AS ENUM ('manual', 'rule', 'model', 'llm', 'transfer')")
    op.execute(
        "ALTER TABLE transactions ALTER COLUMN category_source TYPE category_source "
        "USING category_source::text::category_source"
    )
    op.execute("DROP TYPE category_source_old")
