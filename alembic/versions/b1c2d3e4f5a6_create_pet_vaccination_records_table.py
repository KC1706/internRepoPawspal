"""Create pet vaccination records table

Revision ID: b1c2d3e4f5a6
Revises: a9b8c7d6e5f4
Create Date: 2026-01-14 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'b1c2d3e4f5a6'
down_revision: Union[str, Sequence[str], None] = 'a9b8c7d6e5f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE record_source AS ENUM ('owner', 'provider');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    op.execute("""
        CREATE TABLE pet_vaccination_records (
            id UUID PRIMARY KEY,
            pet_id UUID NOT NULL REFERENCES pet_owner(pet_id) ON DELETE CASCADE,
            stage_id UUID NOT NULL REFERENCES roadmap_stages(id) ON DELETE RESTRICT,
            vaccination_date TIMESTAMP WITH TIME ZONE NOT NULL,
            source record_source NOT NULL,
            provider_id UUID REFERENCES service_providers(sp_id) ON DELETE SET NULL,
            provider_name VARCHAR(255) NOT NULL,
            clinic_name VARCHAR(255),
            clinic_location VARCHAR(255),
            notes TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            created_by UUID NOT NULL REFERENCES users_registration(user_id) ON DELETE RESTRICT,
            CONSTRAINT uq_pet_stage_vaccination UNIQUE (pet_id, stage_id)
        )
    """)


def downgrade() -> None:
    op.drop_table('pet_vaccination_records')
    op.execute('DROP TYPE IF EXISTS record_source')
