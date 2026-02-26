"""update_section_enum_underscores

Revision ID: df6b3e618d46
Revises: 3c3eff83be10
Create Date: 2026-01-23 14:30:18.026804

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'df6b3e618d46'
down_revision: Union[str, Sequence[str], None] = '3c3eff83be10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Rename the old type
    op.execute("ALTER TYPE sectionenum RENAME TO sectionenum_old")

    # 2. Create the new type with underscores
    op.execute("CREATE TYPE sectionenum AS ENUM ('Technical_Team', 'Executive_Leadership', 'Board_of_Directors')")

    # 3. Alter the column to use the new type, converting data
    # We map 'Value with Spaces' -> 'Value_with_Underscores'
    op.execute("""
        ALTER TABLE teams 
        ALTER COLUMN section TYPE sectionenum 
        USING (
            CASE section::text
                WHEN 'Technical Team' THEN 'Technical_Team'::sectionenum
                WHEN 'Executive Leadership' THEN 'Executive_Leadership'::sectionenum
                WHEN 'Board of Directors' THEN 'Board_of_Directors'::sectionenum
                ELSE section::text::sectionenum
            END
        )
    """)

    # 4. Drop the old type
    op.execute("DROP TYPE sectionenum_old")


def downgrade() -> None:
    """Downgrade schema."""
    # Reverse the process
    op.execute("ALTER TYPE sectionenum RENAME TO sectionenum_new")
    op.execute("CREATE TYPE sectionenum AS ENUM ('Technical Team', 'Executive Leadership', 'Board of Directors')")
    op.execute("""
        ALTER TABLE teams 
        ALTER COLUMN section TYPE sectionenum 
        USING (
            CASE section::text
                WHEN 'Technical_Team' THEN 'Technical Team'::sectionenum
                WHEN 'Executive_Leadership' THEN 'Executive Leadership'::sectionenum
                WHEN 'Board_of_Directors' THEN 'Board of Directors'::sectionenum
                ELSE section::text::sectionenum
            END
        )
    """)
    op.execute("DROP TYPE sectionenum_new")
