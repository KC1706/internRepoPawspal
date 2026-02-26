"""Make mobile nullable for Firebase authentication

Revision ID: 20260120002
Revises: 20260120001
Create Date: 2026-01-20 16:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '20260120002'
down_revision: Union[str, Sequence[str], None] = '20260120001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - make mobile nullable since Firebase doesn't provide it."""
    
    # Alter mobile column to be nullable for Firebase users
    op.alter_column('users_registration', 'mobile',
                   existing_type=sa.String(20),
                   nullable=True,
                   existing_nullable=False)


def downgrade() -> None:
    """Downgrade schema - restore mobile NOT NULL constraint."""
    
    # This will fail if there are NULL values, but that's expected
    op.alter_column('users_registration', 'mobile',
                   existing_type=sa.String(20),
                   nullable=False,
                   existing_nullable=True)
