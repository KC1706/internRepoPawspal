"""add_chat_tables_and_marketplace_indexes

Revision ID: f785f69a54ee
Revises: 7aa9afde9c49
Create Date: 2026-01-30 19:46:39.587490

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f785f69a54ee'
down_revision: Union[str, Sequence[str], None] = '7aa9afde9c49'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Upgrade schema - Ultra-Defensive Idempotent logic."""
    conn = op.get_bind()
    
    # 1. Handle Enums & Tables within DO blocks to trap exceptions and keep transaction alive
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            -- Create Enums if missing
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'billingtype') THEN
                CREATE TYPE billingtype AS ENUM ('monthly', 'annually');
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'species') THEN
                CREATE TYPE species AS ENUM ('Dog', 'Cat');
            END IF;

            -- Create Tables IF NOT EXISTS
            CREATE TABLE IF NOT EXISTS subscription (
                id UUID PRIMARY KEY,
                name VARCHAR NOT NULL,
                price FLOAT NOT NULL,
                billing billingtype NOT NULL,
                features VARCHAR[] NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS chat_rooms (
                id UUID PRIMARY KEY,
                name VARCHAR(255),
                is_group BOOLEAN DEFAULT false,
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS chat_participants (
                id UUID PRIMARY KEY,
                room_id UUID NOT NULL REFERENCES chat_rooms(id) ON DELETE CASCADE,
                user_id UUID NOT NULL REFERENCES users_registration(user_id) ON DELETE CASCADE,
                joined_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                unread_count INTEGER DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS chat_messages (
                id UUID PRIMARY KEY,
                room_id UUID NOT NULL REFERENCES chat_rooms(id) ON DELETE CASCADE,
                sender_id UUID NOT NULL REFERENCES users_registration(user_id),
                content TEXT,
                image_url VARCHAR(500),
                is_seen BOOLEAN DEFAULT false,
                is_edited BOOLEAN DEFAULT false,
                is_deleted BOOLEAN DEFAULT false,
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );

        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipped table/enum creation error: %', SQLERRM;
        END $$;
    """))

    # 2. Defensively handle Alters and Indexing
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            -- Drop old table if exists
            DROP TABLE IF EXISTS contact_messages CASCADE;

            -- Alter species columns to Enum type
            ALTER TABLE vaccination_roadmaps ALTER COLUMN species TYPE species USING species::species;
            ALTER TABLE vaccines ALTER COLUMN species TYPE species USING species::species;

            -- Alter registration columns
            ALTER TABLE users_registration ALTER COLUMN email TYPE VARCHAR(255);
            ALTER TABLE users_registration ALTER COLUMN role SET NOT NULL;

            -- Create Indexes IF NOT EXISTS
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_jwt_blacklist_token') THEN
                CREATE UNIQUE INDEX ix_jwt_blacklist_token ON jwt_blacklist(token);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_marketplace_items_category') THEN
                CREATE INDEX ix_marketplace_items_category ON marketplace_items(category);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_users_registration_email') THEN
                CREATE UNIQUE INDEX ix_users_registration_email ON users_registration(email);
            END IF;

        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipped structural alteration error: %', SQLERRM;
        END $$;
    """))

def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('chat_messages', if_exists=True)
    op.drop_table('chat_participants', if_exists=True)
    op.drop_table('chat_rooms', if_exists=True)
    op.drop_table('subscription', if_exists=True)
