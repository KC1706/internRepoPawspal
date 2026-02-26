"""added vaccination_image_paths

Revision ID: a1b2c3d4e5f6
Revises: d5cf271200fe
Create Date: 2026-01-25 16:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'd5cf271200fe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('pet_vaccination_records', sa.Column('image_paths', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('pet_vaccination_records', 'image_paths')
