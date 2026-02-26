"""add_pending_update_delete_to_tips_blogs

Revision ID: fe3b15b76ce6
Revises: 4a99c5623ee5
Create Date: 2026-01-13 04:42:20.941683

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'fe3b15b76ce6'
down_revision: Union[str, Sequence[str], None] = '4a99c5623ee5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add pending_update and pending_delete columns to blog table
    op.add_column('blog', sa.Column('pending_update', sa.JSON(), nullable=True))
    op.add_column('blog', sa.Column('pending_delete', sa.Boolean(), server_default='false', nullable=False))
    
    # Add pending_update and pending_delete columns to tip table
    op.add_column('tip', sa.Column('pending_update', sa.JSON(), nullable=True))
    op.add_column('tip', sa.Column('pending_delete', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove pending columns from tip table
    op.drop_column('tip', 'pending_delete')
    op.drop_column('tip', 'pending_update')
    
    # Remove pending columns from blog table
    op.drop_column('blog', 'pending_delete')
    op.drop_column('blog', 'pending_update')
