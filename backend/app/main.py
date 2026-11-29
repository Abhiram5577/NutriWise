"""NutriWise FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.database import Base, engine, check_db_connection, active_db_url
from app.routers import (
    auth,
    food_diary,
    health_profile,
    symptom,
    lab_result,
    nutrition,
    meal_plans,
    recipes,
    progress,
    deficiency_risk,
)

logger = logging.getLogger("nutriwise")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — create tables on startup if DB is available."""
    try:
        import app.models  # noqa: F401
        Base.metadata.create_all(bind=engine)
        # Ensure newly added HealthProfile columns exist on pre-existing tables
        inspector = inspect(engine)
        if "health_profiles" in inspector.get_table_names():
            existing_cols = {c["name"] for c in inspector.get_columns("health_profiles")}
            new_cols = {
                "cuisine_preference": "VARCHAR(100)",
                "smoking_status": "VARCHAR(50)",
                "pregnancy_status": "VARCHAR(50)",
            }
            with engine.begin() as conn:
                for col_name, col_type in new_cols.items():
                    if col_name not in existing_cols:
                        conn.execute(text(f"ALTER TABLE health_profiles ADD COLUMN {col_name} {col_type}"))
                        logger.info("Added missing column health_profiles.%s", col_name)
        if "lab_results" in inspector.get_table_names():
            lab_cols = {c["name"] for c in inspector.get_columns("lab_results")}
            new_lab_cols = {
                "source": "VARCHAR(20) DEFAULT 'manual'",
                "pdf_filename": "VARCHAR(255)",
            }
            with engine.begin() as conn:
                for col_name, col_type in new_lab_cols.items():
                    if col_name not in lab_cols:
                        conn.execute(text(f"ALTER TABLE lab_results ADD COLUMN {col_name} {col_type}"))
                        logger.info("Added missing column lab_results.%s", col_name)
        logger.info("Database tables created / verified.")
    except Exception as e:
        logger.warning("Could not connect to database on startup: %s", e)
        logger.warning("The server will start, but DB-dependent endpoints will fail.")
    try:
        from app.services.deficiency_service import get_predictor
        get_predictor()
        logger.info("DeficiencyRiskPredictor singleton preloaded.")
    except Exception as e:
        logger.warning("Could not preload DeficiencyRiskPredictor: %s", e)
    yield


app = FastAPI(
    title="NutriWise API",
    description="AI-Powered Nutrition Intelligence System",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow the Vite dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Health-check endpoints ──────────────────────────────────────────────

@app.get("/api/health", tags=["Health"])
def health_check():
    """Basic health check — always returns healthy if the server is up."""
    return {"status": "healthy", "service": "NutriWise API", "version": "0.1.0"}


@app.get("/api/health/db", tags=["Health"])
def health_check_db():
    """Database connectivity check."""
    connected = check_db_connection()
    dialect = "SQLite" if "sqlite" in active_db_url else "PostgreSQL"
    return {
        "status": "connected" if connected else "disconnected",
        "database": dialect,
        "is_fallback": "sqlite" in active_db_url,
    }


# ── Register routers ────────────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(food_diary.router)
app.include_router(health_profile.router)
app.include_router(symptom.router)
app.include_router(lab_result.router)
app.include_router(nutrition.router)
app.include_router(meal_plans.router)
app.include_router(recipes.router)
app.include_router(progress.router)
app.include_router(deficiency_risk.router)


@app.get("/", tags=["Root"])
def root():
    """API root — redirect users to the docs."""
    return {
        "message": "Welcome to NutriWise API",
        "docs": "/docs",
        "health": "/api/health",
    }

