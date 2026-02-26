from sqlalchemy import text
from app.config.database import engine

try:
    with engine.connect() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '66a45e521765';"))
        connection.commit()
        print("Successfully updated alembic_version to 66a45e521765")
except Exception as e:
    print(f"Error: {e}")
