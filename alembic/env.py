from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

import sys
import os
# Add repo root and app directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app')))

from app.config.database import Base
from app.config.settings import settings

# Import all models to ensure they're registered with Base.metadata
try:
    from app.authentication.models import UsersRegistration, JWTBlacklist, RefreshToken
    from app.pet_owners.models import PetOwner
    from app.service_providers.models import ServiceProvider
    from app.services.models import Service
    
    from app.appointments.models import Appointment
    from app.tips.models import Tip
    from app.blogs.models import Blog
    from app.faqs.models import FAQ
    from app.breeds.models import Breed
    from app.location.models import Location
    from app.vaccinations.models import Vaccines
    from app.vaccinations.models import VaccinationRoadmap
    from app.vaccinations.models import RoadmapStage
    from app.category.models import Category
    from app.teams.models import Team
    from app.notifications.models import Notification
    from app.admin.models import AuditLog
    from app.adoption.models import Adoption
    from app.breedify.models import BreedingList
    from app.marketplace.models import Item, Order, OrderItem
    from app.reviews.models import Review
    from app.emr.models import Visit, LabOrder, LabResult, LabResultItem
    from app.sp_labtest.models import LabTest, ServiceProviderLabTest, LabOrderItem
   
    
    print("All models imported successfully")
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Override sqlalchemy.url with the one from environment variable
# sqlalchemy.url = postgresql+psycopg2://postgres:Prasad@localhost:5432/PPC
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
target_metadata = Base.metadata


# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
