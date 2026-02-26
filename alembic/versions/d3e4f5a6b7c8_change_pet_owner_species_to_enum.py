"""Change pet_owner species to enum

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-01-14 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd3e4f5a6b7c8'
down_revision: Union[str, Sequence[str], None] = 'c2d3e4f5a6b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE species AS ENUM ('Dog', 'Cat');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    op.execute("""
        ALTER TABLE pet_owner 
        ALTER COLUMN species TYPE species 
        USING CASE 
            WHEN LOWER(species) = 'dog' THEN 'Dog'::species
            WHEN LOWER(species) = 'cat' THEN 'Cat'::species
            ELSE NULL::species
        END
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE pet_owner ALTER COLUMN species TYPE VARCHAR(100)")
    op.execute("DROP TYPE IF EXISTS species")
