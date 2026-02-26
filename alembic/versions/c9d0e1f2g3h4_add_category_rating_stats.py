"""add_category_rating_stats

Revision ID: c9d0e1f2g3h4
Revises: b8c9d0e1f2g3
Create Date: 2026-02-04 23:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c9d0e1f2g3h4'
down_revision: Union[str, Sequence[str], None] = 'b8c9d0e1f2g3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Add columns with defensive check
    conn = op.get_bind()
    
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='categories' AND column_name='average_rating') THEN
                ALTER TABLE categories ADD COLUMN average_rating FLOAT DEFAULT 0.0;
            END IF;
            
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='categories' AND column_name='total_reviews') THEN
                ALTER TABLE categories ADD COLUMN total_reviews INTEGER DEFAULT 0;
            END IF;

            -- Create indexes
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_categories_average_rating') THEN
                CREATE INDEX ix_categories_average_rating ON categories(average_rating);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_categories_total_reviews') THEN
                CREATE INDEX ix_categories_total_reviews ON categories(total_reviews);
            END IF;

        END $$;
    """))

    # 2. Backfill Data
    # A category rating is the average of all reviews for all providers in that category
    conn.execute(sa.text("""
        UPDATE categories c
        SET 
            average_rating = COALESCE(sub.avg_rating, 0.0),
            total_reviews = COALESCE(sub.review_count, 0)
        FROM (
            SELECT 
                s.category_id, 
                ROUND(AVG(r.rating)::numeric, 1) as avg_rating, 
                COUNT(r.id) as review_count
            FROM reviews r
            JOIN service_providers sp ON r.provider_id = sp.sp_id
            JOIN services s ON sp.sp_id = s.service_provider_id
            WHERE s.category_id IS NOT NULL
            GROUP BY s.category_id
        ) AS sub
        WHERE c.category_id = sub.category_id;
    """))

def downgrade() -> None:
    op.drop_column('categories', 'total_reviews')
    op.drop_column('categories', 'average_rating')
