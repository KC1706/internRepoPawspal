"""Create vaccination roadmap tables

Revision ID: a9b8c7d6e5f4
Revises: fix_tip_blog_uuid
Create Date: 2026-01-14 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'a9b8c7d6e5f4'
down_revision: Union[str, Sequence[str], None] = 'fix_tip_blog_uuid'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create dose_tag enum if it doesn't exist
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE dose_tag AS ENUM ('required', 'booster', 'one_time', 'optional');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Create age_unit enum if it doesn't exist  
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE age_unit AS ENUM ('weeks', 'months', 'years');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Drop old pet_vaccinations table if it exists
    op.execute("DROP TABLE IF EXISTS pet_vaccinations CASCADE")
    
    # Modify vaccines table - drop old columns and add new ones
    op.execute("ALTER TABLE vaccines DROP COLUMN IF EXISTS life_stage CASCADE")
    op.execute("ALTER TABLE vaccines DROP COLUMN IF EXISTS no_of_doses CASCADE")
    op.execute("ALTER TABLE vaccines DROP COLUMN IF EXISTS time_gap_value CASCADE")
    op.execute("ALTER TABLE vaccines DROP COLUMN IF EXISTS time_gap_unit CASCADE")
    op.execute("ALTER TABLE vaccines DROP COLUMN IF EXISTS price CASCADE")
    
    # Add new columns to vaccines table if they don't exist
    op.execute("""
        DO $$ BEGIN
            ALTER TABLE vaccines ADD COLUMN description TEXT;
        EXCEPTION
            WHEN duplicate_column THEN null;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            ALTER TABLE vaccines ADD COLUMN manufacturer VARCHAR(255);
        EXCEPTION
            WHEN duplicate_column THEN null;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            ALTER TABLE vaccines ADD COLUMN is_active BOOLEAN DEFAULT true;
        EXCEPTION
            WHEN duplicate_column THEN null;
        END $$;
    """)
    
    # Update species column length
    op.execute("ALTER TABLE vaccines ALTER COLUMN species TYPE VARCHAR(50)")
    
    # Drop old enums if they exist
    op.execute("DROP TYPE IF EXISTS life_stage CASCADE")
    op.execute("DROP TYPE IF EXISTS time_gap_unit CASCADE")
    
    # Drop tables if they exist (in case of partial migration)
    op.execute("DROP TABLE IF EXISTS roadmap_stages CASCADE")
    op.execute("DROP TABLE IF EXISTS vaccination_roadmaps CASCADE")
    
    # Create vaccination_roadmaps table using raw SQL to avoid enum creation issues
    op.execute("""
        CREATE TABLE vaccination_roadmaps (
            id UUID PRIMARY KEY,
            roadmap_name VARCHAR(255) NOT NULL,
            species VARCHAR(50) NOT NULL,
            description TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL
        )
    """)
    
    # Create roadmap_stages table using raw SQL
    op.execute("""
        CREATE TABLE roadmap_stages (
            id UUID PRIMARY KEY,
            roadmap_id UUID NOT NULL REFERENCES vaccination_roadmaps(id) ON DELETE CASCADE,
            vaccine_id UUID NOT NULL REFERENCES vaccines(id) ON DELETE RESTRICT,
            stage_order INTEGER NOT NULL,
            stage_label VARCHAR(50) NOT NULL,
            dose_tag dose_tag NOT NULL,
            age_value INTEGER NOT NULL,
            age_unit age_unit NOT NULL,
            age_in_days INTEGER NOT NULL,
            note TEXT
        )
    """)


def downgrade() -> None:
    # Drop tables
    op.drop_table('roadmap_stages')
    op.drop_table('vaccination_roadmaps')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS dose_tag')
    op.execute('DROP TYPE IF EXISTS age_unit')
    
    # Restore old vaccines table columns
    op.drop_column('vaccines', 'is_active')
    op.drop_column('vaccines', 'manufacturer')
    op.drop_column('vaccines', 'description')
    
    op.execute("CREATE TYPE life_stage AS ENUM ('baby', 'adult', 'senior')")
    op.execute("CREATE TYPE time_gap_unit AS ENUM ('weeks', 'months', 'years')")
    
    op.add_column('vaccines', sa.Column('life_stage', sa.Enum('baby', 'adult', 'senior', name='life_stage'), nullable=False))
    op.add_column('vaccines', sa.Column('no_of_doses', sa.Integer(), nullable=False))
    op.add_column('vaccines', sa.Column('time_gap_value', sa.Integer(), nullable=False))
    op.add_column('vaccines', sa.Column('time_gap_unit', sa.Enum('weeks', 'months', 'years', name='time_gap_unit'), nullable=False))
    op.add_column('vaccines', sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=False))
    
    op.execute("ALTER TABLE vaccines ALTER COLUMN species TYPE VARCHAR(100)")
