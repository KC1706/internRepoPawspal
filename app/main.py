from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from alembic.config import Config
from alembic import command
from sqlalchemy import text
from app.config.database import engine
from app.authentication.router import router as auth_router
from app.pet_owners.router import router as pet_router
from app.service_providers.router import router as sp_router
from app.services.router import router as services_router
from app.appointments.router import router as appointments_router
from app.admin.router import router as admin_router, logs_router
from app.admin.statistics_router import router as statistics_router
from app.tips.router import router as tips_router
from app.blogs.router import router as blogs_router
from app.breeds.router import router as breeds_router
from app.faqs.router import router as faqs_router
from app.location.router import router as location_router, public_router as location_public_router
from app.vaccinations.router import router as vaccination_router
from app.s3_uploads.router import router as s3_uploads_router
from app.category.router import router as category_router
from app.admin.marketplace_stats_router import router as marketplace_stats_router
from app.admin.adoption_stats_router import router as adoption_stats_router
from app.admin.breedify_stats_router import router as breedify_stats_router
from app.admin.slider_router import router as slider_router
from app.config.firebase import initialize_firebase
from app.teams.router import router as teams_router
from app.contact.router import router as contact_router
from app.notifications.router import router as notifications_router
from app.adoption.router import router as adoption_router
from app.breedify.router import router as breedify_router
from app.marketplace.router import router as marketplace_router
from app.chat.router import router as chat_router
from app.reviews.router import router as reviews_router
from app.lab_tech.router import router as lab_tech_router
from app.emr.router import router as emr_router
from app.sp_labtest.router import router as sp_labtest_router
from app.chat.socket_service import sio
import socketio



import logging
import time
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Simple in-memory rate limiter
class SimpleRateLimiter:
    def __init__(self, requests_per_minute=500):
        self.requests_per_minute = requests_per_minute
        self.requests = defaultdict(list)

    def is_allowed(self, client_ip):
        now = time.time()
        # Clean old requests
        self.requests[client_ip] = [req_time for req_time in self.requests[client_ip]
                                   if now - req_time < 60]

        if len(self.requests[client_ip]) >= self.requests_per_minute:
            return False

        self.requests[client_ip].append(now)
        return True

rate_limiter = SimpleRateLimiter()

app = FastAPI(
    title="Paws Pal Backend API",
    description="API for Paws Pal Connect - Pet Management System",
    version="1.0.0",
)

# Initialize Firebase
initialize_firebase()

# Security configurations (will be moved to bottom for proper middleware order)

app.include_router(auth_router)
app.include_router(pet_router)
app.include_router(sp_router)
app.include_router(services_router)
app.include_router(appointments_router)
app.include_router(admin_router)
app.include_router(logs_router)
app.include_router(statistics_router)
app.include_router(tips_router)
app.include_router(blogs_router)
app.include_router(breeds_router)
app.include_router(faqs_router)
app.include_router(location_router)
app.include_router(location_public_router)
app.include_router(vaccination_router)
app.include_router(s3_uploads_router)
app.include_router(category_router)
app.include_router(teams_router)
app.include_router(contact_router)
app.include_router(notifications_router)
app.include_router(adoption_router)
app.include_router(breedify_router)
app.include_router(marketplace_router)
app.include_router(marketplace_stats_router)
app.include_router(adoption_stats_router)
app.include_router(breedify_stats_router)
app.include_router(slider_router)
app.include_router(chat_router)
app.include_router(reviews_router)
app.include_router(lab_tech_router)
app.include_router(emr_router)
app.include_router(sp_labtest_router)

def run_db_migrations():
    """Run Alembic migrations automatically on startup."""
    try:
        # Find project root (one level up from app/)
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Use alembic.render.ini if it exists (for Render), else alembic.ini
        render_ini = os.path.join(root_dir, "alembic.render.ini")
        default_ini = os.path.join(root_dir, "alembic.ini")
        ini_path = render_ini if os.path.exists(render_ini) else default_ini
        
        if os.path.exists(ini_path):
            logger.info(f"Applying database migrations using {os.path.basename(ini_path)}...")
            alembic_cfg = Config(ini_path)
            # Ensure script location is absolute
            alembic_cfg.set_main_option("script_location", os.path.join(root_dir, "alembic"))
            command.upgrade(alembic_cfg, "head")
            logger.info("Database migrations applied successfully.")
        else:
            logger.warning("Alembic configuration file not found. Skipping auto-migration.")
    except Exception as e:
        logger.error(f"Auto-migration failed: {e}", exc_info=True)
    
    # Self-healing fallback: Ensure the visit assignment column is present
    # This prevents 500 errors if Alembic versioning gets out of sync on Render
    try:
        from app.config.database import engine
        from sqlalchemy import text
        with engine.connect() as conn:
            # Check for column in emr_visits
            conn.execute(text("""
                DO $$ 
                BEGIN 
                    -- Emr Visits Column
                    BEGIN
                        ALTER TABLE emr_visits ADD COLUMN assigned_lab_tech_id UUID;
                    EXCEPTION
                        WHEN duplicate_column THEN NULL;
                    END;
                    
                    BEGIN
                        CREATE INDEX ix_emr_visits_assigned_lab_tech_id ON emr_visits (assigned_lab_tech_id);
                    EXCEPTION
                        WHEN duplicate_table OR duplicate_object THEN NULL;
                    END;
                    
                    -- Emr Lab Orders Column
                    BEGIN
                        ALTER TABLE emr_lab_orders ADD COLUMN assigned_lab_tech_id UUID;
                    EXCEPTION
                        WHEN duplicate_column THEN NULL;
                    END;
                    
                    BEGIN
                        CREATE INDEX ix_emr_lab_orders_assigned_lab_tech_id ON emr_lab_orders (assigned_lab_tech_id);
                    EXCEPTION
                        WHEN duplicate_table OR duplicate_object THEN NULL;
                    END;
                    BEGIN
                        CREATE TABLE IF NOT EXISTS lab_tests (
                            id UUID PRIMARY KEY,
                            name VARCHAR(200) NOT NULL,
                            code VARCHAR(50),
                            description TEXT,
                            category VARCHAR(100),
                            is_base BOOLEAN DEFAULT FALSE,
                            created_by_id UUID,
                            created_at TIMESTAMPTZ DEFAULT NOW(),
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        );
                        CREATE INDEX IF NOT EXISTS ix_lab_tests_is_base ON lab_tests (is_base);
                    EXCEPTION WHEN OTHERS THEN NULL; END;

                    BEGIN
                        CREATE TABLE IF NOT EXISTS sp_lab_test_prices (
                            id UUID PRIMARY KEY,
                            sp_id UUID NOT NULL,
                            lab_test_id UUID NOT NULL REFERENCES lab_tests(id),
                            price FLOAT DEFAULT 0.0,
                            created_at TIMESTAMPTZ DEFAULT NOW(),
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        );
                        CREATE UNIQUE INDEX IF NOT EXISTS idx_sp_lab_test ON sp_lab_test_prices (sp_id, lab_test_id);
                    EXCEPTION WHEN OTHERS THEN NULL; END;

                    BEGIN
                        CREATE TABLE IF NOT EXISTS emr_lab_order_items (
                            id UUID PRIMARY KEY,
                            order_id UUID NOT NULL REFERENCES emr_lab_orders(id) ON DELETE CASCADE,
                            lab_test_id UUID NOT NULL REFERENCES lab_tests(id),
                            price_at_order FLOAT NOT NULL,
                            created_at TIMESTAMPTZ DEFAULT NOW()
                        );
                        CREATE INDEX IF NOT EXISTS ix_emr_lab_order_items_order_id ON emr_lab_order_items (order_id);
                    EXCEPTION WHEN OTHERS THEN NULL; END;

                    -- Auto-seed if empty
                    BEGIN
                        IF NOT EXISTS (SELECT 1 FROM lab_tests LIMIT 1) THEN
                            INSERT INTO lab_tests (id, name, code, description, category, is_base) VALUES
                            ('550e8400-e29b-41d4-a716-446655440001', 'Complete Blood Count', 'CBC', 'Analysis of white blood cells, red blood cells, and platelets. Used to detect anemia, infection, and inflammation.', 'Hematology', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440002', 'Basic Metabolic Panel', 'BMP', 'Measures glucose, calcium, and electrolytes. Assesses kidney function and blood sugar levels.', 'Chemistry', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440003', 'Urinalysis', 'UA', 'Physical, chemical, and microscopic examination of urine. Detects UTI, kidney disease, and diabetes.', 'Diagnostics', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440004', 'Fecal Examination', 'FECAL', 'Screening for intestinal parasites like roundworms, hookworms, and giardia.', 'Parasitology', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440005', 'Heartworm Test', 'HTW', 'Detection of Dirofilaria immitis antigens in the blood.', 'Parasitology', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440006', 'Total T4 (Thyroid)', 'T4', 'Screening for hyperthyroidism (cats) or hypothyroidism (dogs).', 'Endocrinology', TRUE),
                            ('550e8400-e29b-41d4-a716-446655440007', 'Skin Cytology', 'SKIN', 'Microscopic exam of skin cells to detect yeast, bacteria, or abnormal cells.', 'Dermatology', TRUE);
                        END IF;
                    EXCEPTION WHEN OTHERS THEN NULL; END;
                END $$;
            """))
            conn.commit()
            logger.info("Self-healing: Verified/Created assigned_lab_tech_id columns successfully.")
    except Exception as heal_err:
        logger.warning(f"Self-healing check failed (might be expected if DB is restricted): {heal_err}")

# Run migrations immediately on startup
run_db_migrations()


# Mount uploads directory for static file serving (legacy support)
uploads_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads")
if not os.path.exists(uploads_dir):
    os.makedirs(uploads_dir)
app.mount("/uploads", StaticFiles(directory=uploads_dir), name="uploads")



@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host
    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=429, detail="Too many requests")
    response = await call_next(request)
    return response

# --- MIDDLEWARE CHAIN (ORDER MATTERS) ---
# Middlewares added later wrap those added earlier.
# We want CORS to be the OUTERMOST middleware so it catches errors from other middlewares.

# 1. Trusted Host (Inner)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]
)

# 2. CORS (Outer)
# NOTE: When allow_credentials=True, allow_origins cannot be ["*"]. 
# It must be a specific list or handled via allow_origin_regex.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "https://pawspalconnectdemo.netlify.app",
        "https://pawspalconnect.netlify.app",
        "https://paws-pal-connect-website.netlify.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "Welcome to Paws Pal Connect API's!"}

@app.get("/health")
def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "service": "Paws Pal Backend",
        "version": "1.0.0"
    }

# Wrap app with Socket.IO ASGI application
app = socketio.ASGIApp(sio, app)
