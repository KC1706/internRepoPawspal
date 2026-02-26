"""add_slider_images_table

Revision ID: a7b8c9d0e1f2
Revises: e6b9c9e8d7f6
Create Date: 2026-02-04 21:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a7b8c9d0e1f2'
down_revision: Union[str, Sequence[str], None] = 'e6b9c9e8d7f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Create slider_images table with defensive check."""
    conn = op.get_bind()
    
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            CREATE TABLE IF NOT EXISTS slider_images (
                id UUID PRIMARY KEY,
                image_key VARCHAR(500) NOT NULL,
                click_url VARCHAR(500),
                title VARCHAR(200),
                "order" INTEGER DEFAULT 0,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );

            -- Indexes for performance
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_slider_images_order') THEN
                CREATE INDEX ix_slider_images_order ON slider_images("order");
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_slider_images_is_active') THEN
                CREATE INDEX ix_slider_images_is_active ON slider_images(is_active);
            END IF;

        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipped structural alteration error: %', SQLERRM;
        END $$;
    """))

def downgrade() -> None:
    """Drop slider_images table."""
    op.drop_table('slider_images', if_exists=True)
