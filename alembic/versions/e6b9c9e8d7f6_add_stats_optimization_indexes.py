"""add_stats_optimization_indexes

Revision ID: e6b9c9e8d7f6
Revises: 228271b379a4
Create Date: 2026-02-04 21:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e6b9c9e8d7f6'
down_revision: Union[str, Sequence[str], None] = '228271b379a4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Add indexes for high-performance statistics queries."""
    # Using raw SQL with IF NOT EXISTS for robustness in local/prod environments
    conn = op.get_bind()
    
    conn.execute(sa.text("""
        DO $$ 
        BEGIN
            -- 1. Adoption Table Indexes
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_species') THEN
                CREATE INDEX ix_adoption_species ON adoption(species);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_breed') THEN
                CREATE INDEX ix_adoption_breed ON adoption(breed);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_is_active') THEN
                CREATE INDEX ix_adoption_is_active ON adoption(is_active);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_vaccinated') THEN
                CREATE INDEX ix_adoption_vaccinated ON adoption(vaccinated);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_neutered') THEN
                CREATE INDEX ix_adoption_neutered ON adoption(neutered);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_adoption_created_at') THEN
                CREATE INDEX ix_adoption_created_at ON adoption(created_at);
            END IF;

            -- 2. Breedify (BreedingList) Table Indexes
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_breeding_list_is_active') THEN
                CREATE INDEX ix_breeding_list_is_active ON breeding_list(is_active);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_breeding_list_vaccination_status') THEN
                CREATE INDEX ix_breeding_list_vaccination_status ON breeding_list(vaccination_status);
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_breeding_list_created_at') THEN
                CREATE INDEX ix_breeding_list_created_at ON breeding_list(created_at);
            END IF;

            -- 3. PetOwner Table Indexes
            IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ix_pet_owner_breed') THEN
                CREATE INDEX ix_pet_owner_breed ON pet_owner(breed);
            END IF;

        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipped index creation error: %', SQLERRM;
        END $$;
    """))

def downgrade() -> None:
    """Remove indexes."""
    op.drop_index('ix_adoption_species', table_name='adoption', if_exists=True)
    op.drop_index('ix_adoption_breed', table_name='adoption', if_exists=True)
    op.drop_index('ix_adoption_is_active', table_name='adoption', if_exists=True)
    op.drop_index('ix_adoption_vaccinated', table_name='adoption', if_exists=True)
    op.drop_index('ix_adoption_neutered', table_name='adoption', if_exists=True)
    op.drop_index('ix_adoption_created_at', table_name='adoption', if_exists=True)
    
    op.drop_index('ix_breeding_list_is_active', table_name='breeding_list', if_exists=True)
    op.drop_index('ix_breeding_list_vaccination_status', table_name='breeding_list', if_exists=True)
    op.drop_index('ix_breeding_list_created_at', table_name='breeding_list', if_exists=True)
    
    op.drop_index('ix_pet_owner_breed', table_name='pet_owner', if_exists=True)
