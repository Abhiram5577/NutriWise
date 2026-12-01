"""NutriWise FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, jwt
from sqlalchemy import inspect, text

from app.config import settings
from app.database import Base, engine, check_db_connection, active_db_url
from app.routers import (
    auth,
    food_diary,
    health_profile,
    symptom,
    lab_result,
    nutrition,
    deficiency_risk,
    food_recommendations,
    meal_plans,
    recipes,
    progress,
)

logger = logging.getLogger("nutriwise")
audit_logger = logging.getLogger("nutriwise.audit")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — create tables on startup if DB is available."""
    try:
        import app.models  # noqa: F401
        inspector = inspect(engine)
        if "meal_plans" in inspector.get_table_names():
            mp_cols = {c["name"] for c in inspector.get_columns("meal_plans")}
            required_mp_cols = {"is_active", "daily_calorie_target", "applied_filters", "target_deficiencies"}
            if not required_mp_cols.issubset(mp_cols):
                cascade = " CASCADE" if engine.dialect.name == "postgresql" else ""
                with engine.begin() as conn:
                    conn.execute(text(f"DROP TABLE IF EXISTS meal_plan_items{cascade}"))
                    conn.execute(text(f"DROP TABLE IF EXISTS meal_plan_days{cascade}"))
                    conn.execute(text(f"DROP TABLE IF EXISTS meal_plans{cascade}"))
                logger.info("Replaced legacy meal_plans table with updated schema.")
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
        json_col_type = "JSON" if engine.dialect.name == "postgresql" else "TEXT"
        if "users" in inspector.get_table_names():
            user_cols = {c["name"] for c in inspector.get_columns("users")}
            new_user_cols = {
                "phone": "VARCHAR(30)",
                "date_of_birth": "VARCHAR(20)",
                "avatar_url": "TEXT",
                "notification_prefs": json_col_type,
                "read_notification_ids": json_col_type,
                "token_version": "INTEGER NOT NULL DEFAULT 1",
            }
            with engine.begin() as conn:
                for col_name, col_type in new_user_cols.items():
                    if col_name not in user_cols:
                        conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}"))
                        logger.info("Added missing column users.%s", col_name)
        for tbl_name, default_clause in (("food_diary_entries", ""), ("food_items", " DEFAULT 0.0")):
            if tbl_name in inspector.get_table_names():
                tbl_cols = {c["name"] for c in inspector.get_columns(tbl_name)}
                with engine.begin() as conn:
                    for col_name in ("magnesium_mg", "zinc_mg", "vitamin_b6_mg"):
                        if col_name not in tbl_cols:
                            conn.execute(text(f"ALTER TABLE {tbl_name} ADD COLUMN {col_name} FLOAT{default_clause}"))
                            logger.info("Added missing column %s.%s", tbl_name, col_name)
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

# CORS — configured via settings.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_audit_user_id(request: Request) -> str:
    """Safely extract user_id from Bearer JWT without touching request/response payloads."""
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return "anonymous"
    token = auth_header.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        sub = payload.get("sub")
        return str(sub) if sub is not None else "anonymous"
    except JWTError:
        return "invalid_token"


@app.middleware("http")
async def security_and_audit_middleware(request: Request, call_next):
    """Attach HIPAA-aligned transport/browser security headers and emit PHI-safe audit logs."""
    response = await call_next(request)

    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    user_id = _extract_audit_user_id(request)
    audit_logger.info(
        "audit user_id=%s method=%s path=%s status=%s timestamp=%s",
        user_id,
        request.method,
        request.url.path,
        response.status_code,
        datetime.now(timezone.utc).isoformat(),
    )
    return response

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
app.include_router(deficiency_risk.router)
app.include_router(food_recommendations.router)
app.include_router(meal_plans.router)
app.include_router(recipes.router)
app.include_router(progress.router)


@app.get("/", tags=["Root"])
def root():
    """API root — redirect users to the docs."""
    return {
        "message": "Welcome to NutriWise API",
        "docs": "/docs",
        "health": "/api/health",
    }

