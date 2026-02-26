from app.config.database import engine
from sqlalchemy import text

def run_migration():
    with engine.connect() as conn:
        print("Checking blog table schema...")
        
        # Add pending_update
        try:
            conn.execute(text("ALTER TABLE blog ADD COLUMN pending_update JSON"))
            print("Added column: pending_update")
        except Exception as e:
            print(f"Column pending_update might already exist: {e}")

        # Add pending_delete
        try:
            conn.execute(text("ALTER TABLE blog ADD COLUMN pending_delete BOOLEAN DEFAULT 0"))
            print("Added column: pending_delete")
        except Exception as e:
            print(f"Column pending_delete might already exist: {e}")
            
        conn.commit()
        print("Migration completed.")

if __name__ == "__main__":
    run_migration()
