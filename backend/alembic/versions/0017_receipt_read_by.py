"""Remember how a receipt was read (PDF text layer or text recognition)

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-23 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0017'
down_revision: Union[str, Sequence[str], None] = '0016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    read_by = sa.Enum('text', 'ocr', name='receipt_read_by')
    read_by.create(op.get_bind())
    op.add_column('receipts', sa.Column('read_by', read_by, nullable=True))
    # Everything parsed so far came from the text layer of a PDF
    op.execute("UPDATE receipts SET read_by = 'text' WHERE status = 'parsed'")


def downgrade() -> None:
    op.drop_column('receipts', 'read_by')
    op.execute("DROP TYPE receipt_read_by")
