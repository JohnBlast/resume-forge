from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.logging_config import setup_logging

setup_logging()
log = logging.getLogger("resumeforge")
from app.routes import (
    profile,
    bullet_bank,
    skills_bank,
    few_shot,
    applications,
    generation,
    ats_score,
    checker,
    hr_reviewer,
    consistency_check,
    bullet_improvement,
    versions,
    model_config,
    seed_routes,
    gap_action,
    export,
    auth_google,
    qa_generator as qa_generator_routes,
    baseline,
    decision,
    feedback,
)

async def _migrate_sqlite_schema():
    """Add columns introduced after initial DB creation (no Alembic on all paths)."""
    from app.config import get_settings
    from app.database import engine

    settings = get_settings()
    if "sqlite" not in settings.database_url.lower():
        return
    stmts = [
        "ALTER TABLE user_profiles ADD COLUMN page_limit INTEGER NOT NULL DEFAULT 2",
        "ALTER TABLE user_profiles ADD COLUMN min_bullets_per_role INTEGER NOT NULL DEFAULT 3",
        "ALTER TABLE user_profiles ADD COLUMN bullet_preserve_threshold INTEGER",
        "ALTER TABLE selected_bullets ADD COLUMN preserved BOOLEAN",
        "ALTER TABLE applications ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE applications ADD COLUMN include_early_careers BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE applications ADD COLUMN resume_excluded_positions TEXT",
        "ALTER TABLE application_versions ADD COLUMN export_doc_url VARCHAR(1024)",
        "ALTER TABLE user_profiles ADD COLUMN export_doc_title_template VARCHAR(256)",
        "ALTER TABLE user_profiles ADD COLUMN qa_tone_source VARCHAR(32) NOT NULL DEFAULT 'preset'",
        "ALTER TABLE user_profiles ADD COLUMN qa_tone_preset VARCHAR(32)",
        "ALTER TABLE user_profiles ADD COLUMN qa_writing_sample TEXT",
        "ALTER TABLE user_profiles ADD COLUMN qa_tone_profile TEXT",
        "ALTER TABLE user_profiles ADD COLUMN baseline_original_filename VARCHAR(512)",
        "ALTER TABLE user_profiles ADD COLUMN baseline_file_path VARCHAR(1024)",
        "ALTER TABLE user_profiles ADD COLUMN baseline_extracted_text TEXT",
        "ALTER TABLE applications ADD COLUMN use_baseline_comparison BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE applications ADD COLUMN baseline_comparison_snapshot TEXT",
        "ALTER TABLE applications ADD COLUMN baseline_hr_report TEXT",
        "ALTER TABLE applications ADD COLUMN selected_resume_source VARCHAR(20)",
    ]
    create_feedback = """
    CREATE TABLE IF NOT EXISTS user_feedback_events (
        event_id VARCHAR(36) PRIMARY KEY,
        event_type VARCHAR(64) NOT NULL,
        payload TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """
    create_llm_usage = """
    CREATE TABLE IF NOT EXISTS llm_usage_events (
        event_id VARCHAR(36) PRIMARY KEY,
        application_id VARCHAR(36) NOT NULL REFERENCES applications(application_id) ON DELETE CASCADE,
        trigger VARCHAR(64) NOT NULL,
        trigger_label VARCHAR(256) NOT NULL,
        provider VARCHAR(32) NOT NULL,
        model VARCHAR(128) NOT NULL,
        input_tokens INTEGER,
        output_tokens INTEGER,
        cost_usd REAL NOT NULL,
        cost_basis VARCHAR(32) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """
    create_llm_usage_idx = (
        "CREATE INDEX IF NOT EXISTS ix_llm_usage_events_application_id ON llm_usage_events(application_id)"
    )
    async with engine.begin() as conn:
        for stmt in stmts:
            try:
                await conn.execute(text(stmt))
            except OperationalError as e:
                msg = str(e).lower()
                if "duplicate column" in msg or "already exists" in msg:
                    continue
                raise
        await conn.execute(text("DROP TABLE IF EXISTS baseline_resumes"))
        try:
            await conn.execute(text(create_feedback))
        except OperationalError:
            pass
        try:
            await conn.execute(text(create_llm_usage))
            await conn.execute(text(create_llm_usage_idx))
        except OperationalError:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("ResumeForge API starting")
    await _migrate_sqlite_schema()
    yield
    log.info("ResumeForge API shutting down")


app = FastAPI(
    title="ResumeForge API",
    description="Locally-run AI career coach — JD fit recommendations from your bullet and skills banks",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        log.info(
            "%s %s %d %.0fms",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            extra={"method": request.method, "path": request.url.path, "status_code": response.status_code, "duration_ms": round(duration_ms, 2)},
        )
        return response
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        log.error(
            "%s %s ERROR %.0fms: %s",
            request.method,
            request.url.path,
            duration_ms,
            str(exc),
            extra={"method": request.method, "path": request.url.path, "duration_ms": round(duration_ms, 2), "error": str(exc)},
        )
        raise


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


app.include_router(profile.router)
app.include_router(bullet_bank.router)
app.include_router(skills_bank.router)
app.include_router(few_shot.router)
app.include_router(applications.router)
app.include_router(generation.router)
app.include_router(ats_score.router)
app.include_router(checker.router)
app.include_router(hr_reviewer.router)
app.include_router(consistency_check.router)
app.include_router(bullet_improvement.router)
app.include_router(versions.router)
app.include_router(model_config.router)
app.include_router(seed_routes.router)
app.include_router(gap_action.router)
app.include_router(export.router)
app.include_router(auth_google.router)
app.include_router(qa_generator_routes.router)
app.include_router(qa_generator_routes.tone_router)
app.include_router(baseline.router)
app.include_router(decision.router)
app.include_router(feedback.router)
# Alias: redirect URI sometimes registered as /auth/google/callback (missing /api/) → was 404
app.add_api_route(
    "/auth/google/callback",
    auth_google.google_auth_callback,
    methods=["GET"],
    tags=["google-auth"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Log unhandled exceptions and return JSON error. Pass through HTTPException."""
    from fastapi import HTTPException
    from fastapi.responses import JSONResponse
    if isinstance(exc, HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail} if isinstance(exc.detail, str) else {"detail": str(exc.detail)},
        )
    log.exception("Unhandled exception")
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/api/config")
async def get_config():
    """Expose non-sensitive config for frontend (e.g., feature flags)."""
    return {
        "product_mode": "career_coach",
    }
