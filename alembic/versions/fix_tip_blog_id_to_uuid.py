"""fix_tip_blog_id_to_uuid

Revision ID: fix_tip_blog_uuid
Revises: fe3b15b76ce6
Create Date: 2026-01-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = 'fix_tip_blog_uuid'
down_revision: Union[str, Sequence[str], None] = 'fe3b15b76ce6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Fix tip and blog id columns to UUID type."""
    
    # For tip table - drop default, alter id column from INTEGER to UUID, set new default
    op.execute("ALTER TABLE tip ALTER COLUMN id DROP DEFAULT")
    op.execute("ALTER TABLE tip ALTER COLUMN id TYPE UUID USING gen_random_uuid()")
    op.execute("ALTER TABLE tip ALTER COLUMN id SET DEFAULT gen_random_uuid()")
    
    # For blog table - drop default, alter id column from INTEGER to UUID, set new default
    op.execute("ALTER TABLE blog ALTER COLUMN id DROP DEFAULT")
    op.execute("ALTER TABLE blog ALTER COLUMN id TYPE UUID USING gen_random_uuid()")
    op.execute("ALTER TABLE blog ALTER COLUMN id SET DEFAULT gen_random_uuid()")


def downgrade() -> None:
    """Revert to INTEGER id (not recommended - data loss)."""
    # This downgrade will lose data - UUIDs cannot be converted back to integers
    pass
