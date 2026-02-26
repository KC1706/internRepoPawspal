"""Add constraint to ensure stage_order >= 1 in roadmap_stages

Revision ID: fix_stage_order_constraint
Revises: c2d3e4f5a6b7
Create Date: 2026-01-17 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'fix_stage_order_constraint'
down_revision: Union[str, Sequence[str], None] = 'c2d3e4f5a6b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute("""
        ALTER TABLE roadmap_stages
        ADD CONSTRAINT stage_order_min CHECK (stage_order >= 1);
    """)

def downgrade() -> None:
    op.execute("""
        ALTER TABLE roadmap_stages
        DROP CONSTRAINT IF EXISTS stage_order_min;
    """)
