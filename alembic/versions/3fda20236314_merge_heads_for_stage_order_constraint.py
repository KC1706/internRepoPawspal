"""Merge heads for stage_order constraint

Revision ID: 3fda20236314
Revises: d3e4f5a6b7c8, fix_stage_order_constraint
Create Date: 2026-01-17 20:32:39.119562

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3fda20236314'
down_revision: Union[str, Sequence[str], None] = ('d3e4f5a6b7c8', 'fix_stage_order_constraint')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
