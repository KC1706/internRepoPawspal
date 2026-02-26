"""Add created_at column to refresh_tokens table

Revision ID: 20260120003
Revises: 20260120002
Create Date: 2026-01-20 10:55:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import func


# revision identifiers, used by Alembic.
revision = '20260120003'
down_revision = '20260120002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add created_at column with default value
    op.add_column(
        'refresh_tokens',
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=func.now(),
            nullable=False
        )
    )


def downgrade() -> None:
    # Remove created_at column
    op.drop_column('refresh_tokens', 'created_at')
