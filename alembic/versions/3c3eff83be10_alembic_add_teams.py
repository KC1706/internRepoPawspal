"""alembic add teams

Revision ID: 3c3eff83be10
Revises: 20260120004
Create Date: 2026-01-23 14:16:33.445340

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3c3eff83be10'
down_revision: Union[str, Sequence[str], None] = '20260120004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create the SectionEnum type if it doesn't exist (using raw SQL to avoid SQLAlchemy auto-creation)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE sectionenum AS ENUM ('Technical Team', 'Executive Leadership', 'Board of Directors');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    # Create teams table using raw SQL to avoid enum auto-creation issues
    op.execute("""
        CREATE TABLE IF NOT EXISTS teams (
            id UUID PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            position VARCHAR(100) NOT NULL,
            section sectionenum NOT NULL,
            linkedin_url VARCHAR(255),
            image_path VARCHAR(500),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL
        )
    """)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('teams')
    op.execute("DROP TYPE IF EXISTS sectionenum")
