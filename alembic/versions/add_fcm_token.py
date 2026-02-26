"""add fcm_token to users_registration

Revision ID: add_fcm_token
Revises: make_user_id_nullable
Create Date: 2026-01-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'add_fcm_token'
down_revision: Union[str, None] = 'make_user_id_nullable'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add fcm_token column to users_registration table
    op.add_column('users_registration', 
                  sa.Column('fcm_token', sa.String(500), nullable=True))


def downgrade() -> None:
    # Remove fcm_token column
    op.drop_column('users_registration', 'fcm_token')
