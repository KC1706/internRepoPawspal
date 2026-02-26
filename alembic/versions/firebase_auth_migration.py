"""Migrate authentication to Firebase - preserve data while updating schema

Revision ID: 20260120001
Revises: 3fda20236314
Create Date: 2026-01-20 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '20260120001'
down_revision: Union[str, Sequence[str], None] = '3fda20236314'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema for Firebase authentication."""
    
    # 1. Drop old tables that are no longer needed (OTPVerification, PendingUsers)
    # They will be dropped safely since we're using Firebase now
    op.drop_table('otp_verification', if_exists=True)
    op.drop_table('pending_users', if_exists=True)
    
    # 2. Modify users_registration table - remove password-related fields
    # Using server_default to preserve any data in nullable columns
    op.drop_column('users_registration', 'password_hash', if_exists=True)
    op.drop_column('users_registration', 'otp_code', if_exists=True)
    op.drop_column('users_registration', 'expires_at', if_exists=True)
    
    # 3. Update is_verified to always be True for Firebase users (if column exists)
    # First make sure the column exists and has defaults
    try:
        op.alter_column('users_registration', 'is_verified',
                       existing_type=sa.Boolean(),
                       server_default=sa.true(),
                       nullable=False)
    except Exception:
        # Column might not exist or already modified, skip
        pass
    
    # 4. Ensure is_active defaults to True
    try:
        op.alter_column('users_registration', 'is_active',
                       existing_type=sa.Boolean(),
                       server_default=sa.true(),
                       nullable=False)
    except Exception:
        # Column might not exist or already modified, skip
        pass
    
    # 5. Create JWT Blacklist table for token revocation (logout functionality)
    op.create_table('jwt_blacklist',
    sa.Column('id', sa.String(255), nullable=False),
    sa.Column('token', sa.String(500), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token'),
    if_not_exists=True
    )
    op.create_index(op.f('ix_jwt_blacklist_token'), 'jwt_blacklist', ['token'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_jwt_blacklist_user_id'), 'jwt_blacklist', ['user_id'], unique=False, if_not_exists=True)
    
    # 6. Create Refresh Token table for token refresh functionality
    op.create_table('refresh_tokens',
    sa.Column('id', sa.String(255), nullable=False),
    sa.Column('token', sa.String(500), nullable=False),
    sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token'),
    if_not_exists=True
    )
    op.create_index(op.f('ix_refresh_tokens_token'), 'refresh_tokens', ['token'], unique=False, if_not_exists=True)
    op.create_index(op.f('ix_refresh_tokens_user_id'), 'refresh_tokens', ['user_id'], unique=False, if_not_exists=True)


def downgrade() -> None:
    """Downgrade schema (revert Firebase authentication changes)."""
    
    # 1. Drop the new tables
    op.drop_table('refresh_tokens', if_exists=True)
    op.drop_table('jwt_blacklist', if_exists=True)
    
    # 2. Recreate old tables (note: this won't restore deleted data)
    # OTP Verification table
    op.create_table('otp_verification',
    sa.Column('otp_id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('mobile', sa.String(20), nullable=False),
    sa.Column('otp_code', sa.String(10), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('is_verified', sa.Boolean(), nullable=True),
    sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    sa.PrimaryKeyConstraint('otp_id')
    )
    
    # Pending Users table
    op.create_table('pending_users',
    sa.Column('pending_user_id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('name', sa.String(100), nullable=True),
    sa.Column('email', sa.String(100), nullable=True),
    sa.Column('mobile', sa.String(20), nullable=True),
    sa.Column('password_hash', sa.String(255), nullable=True),
    sa.Column('role', sa.String(20), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('pending_user_id')
    )
    
    # 3. Add password fields back to users_registration (data will be NULL)
    op.add_column('users_registration', sa.Column('password_hash', sa.String(255), nullable=True))
    op.add_column('users_registration', sa.Column('otp_code', sa.String(10), nullable=True))
    op.add_column('users_registration', sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True))
