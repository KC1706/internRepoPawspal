"""Change id columns to UUID type with auto-generation

Revision ID: 20260120004
Revises: 20260120003
Create Date: 2026-01-20 10:58:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
import uuid


# revision identifiers, used by Alembic.
revision = '20260120004'
down_revision = '20260120003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Drop the old id column and recreate as UUID with proper handling for existing data
    # For jwt_blacklist
    op.drop_constraint('jwt_blacklist_pkey', 'jwt_blacklist', type_='primary')
    op.drop_column('jwt_blacklist', 'id')
    op.add_column(
        'jwt_blacklist',
        sa.Column('id', UUID(as_uuid=True), nullable=True)
    )
    # Fill with generated UUIDs
    op.execute("UPDATE jwt_blacklist SET id = gen_random_uuid() WHERE id IS NULL")
    # Make it NOT NULL and primary key
    op.alter_column('jwt_blacklist', 'id', nullable=False)
    op.create_primary_key('jwt_blacklist_pkey', 'jwt_blacklist', ['id'])
    
    # For refresh_tokens
    op.drop_constraint('refresh_tokens_pkey', 'refresh_tokens', type_='primary')
    op.drop_column('refresh_tokens', 'id')
    op.add_column(
        'refresh_tokens',
        sa.Column('id', UUID(as_uuid=True), nullable=True)
    )
    # Fill with generated UUIDs
    op.execute("UPDATE refresh_tokens SET id = gen_random_uuid() WHERE id IS NULL")
    # Make it NOT NULL and primary key
    op.alter_column('refresh_tokens', 'id', nullable=False)
    op.create_primary_key('refresh_tokens_pkey', 'refresh_tokens', ['id'])


def downgrade() -> None:
    # Revert to string-based ids (downgrade path)
    # For refresh_tokens
    op.drop_constraint('refresh_tokens_pkey', 'refresh_tokens', type_='primary')
    op.drop_column('refresh_tokens', 'id')
    op.add_column(
        'refresh_tokens',
        sa.Column('id', sa.String(255), nullable=False, primary_key=True)
    )
    
    # For jwt_blacklist
    op.drop_constraint('jwt_blacklist_pkey', 'jwt_blacklist', type_='primary')
    op.drop_column('jwt_blacklist', 'id')
    op.add_column(
        'jwt_blacklist',
        sa.Column('id', sa.String(255), nullable=False, primary_key=True)
    )
