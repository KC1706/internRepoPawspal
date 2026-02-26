"""add_sp_rating_stats

Revision ID: b8c9d0e1f2g3
Revises: a7b8c9d0e1f2
Create Date: 2026-02-04 22:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b8c9d0e1f2g3'
down_revision: Union[str, Sequence[str], None] = 'a7b8c9d0e1f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Add columns with defensive check
    conn = op.get_bind()
    
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='service_providers' AND column_name='average_rating') THEN
                ALTER TABLE service_providers ADD COLUMN average_rating FLOAT DEFAULT 0.0;
            END IF;
            
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='service_providers' AND column_name='total_reviews') THEN
                ALTER TABLE service_providers ADD COLUMN total_reviews INTEGER DEFAULT 0;
            END IF;

            -- Create indexes
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_service_providers_average_rating') THEN
                CREATE INDEX ix_service_providers_average_rating ON service_providers(average_rating);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_service_providers_total_reviews') THEN
                CREATE INDEX ix_service_providers_total_reviews ON service_providers(total_reviews);
            END IF;

        END $$;
    """))

    # 2. Backfill Data from existing reviews
    conn.execute(sa.text("""
        UPDATE service_providers sp
        SET 
            average_rating = COALESCE(sub.avg_rating, 0.0),
            total_reviews = COALESCE(sub.review_count, 0)
        FROM (
            SELECT 
                provider_id, 
                ROUND(AVG(rating)::numeric, 1) as avg_rating, 
                COUNT(id) as review_count
            FROM reviews
            GROUP BY provider_id
        ) AS sub
        WHERE sp.sp_id = sub.provider_id;
    """))

def downgrade() -> None:
    op.drop_column('service_providers', 'total_reviews')
    op.drop_column('service_providers', 'average_rating')
