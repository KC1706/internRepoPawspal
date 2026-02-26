"""make tip and blog user_id nullable for admin

Revision ID: make_user_id_nullable
Revises: 
Create Date: 2026-01-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'make_user_id_nullable'
down_revision: Union[str, None] = '95e998e5a7c1'  # Chain from current head
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Make user_id nullable in tip table
    op.alter_column('tip', 'user_id',
                    existing_type=sa.UUID(),
                    nullable=True)
    
    # Make user_id nullable in blog table
    op.alter_column('blog', 'user_id',
                    existing_type=sa.UUID(),
                    nullable=True)


def downgrade() -> None:
    # Revert blog user_id to not nullable
    op.alter_column('blog', 'user_id',
                    existing_type=sa.UUID(),
                    nullable=False)
    
    # Revert tip user_id to not nullable
    op.alter_column('tip', 'user_id',
                    existing_type=sa.UUID(),
                    nullable=False)
