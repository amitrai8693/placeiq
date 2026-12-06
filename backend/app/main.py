import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.errors import register_exception_handlers
from app.routers import (
    admin,
    analyzer,
    applications,
    auth,
    chat,
    common,
    interviews,
    jobs,
    predictions,
    projects,
    quizzes,
    resumes,
    roadmaps,
    roles,
    skills,
    students,
    timscdr,
    tpo,
)
from app.services.bootstrap_service import bootstrap_empty_database
from app.services.ml_service import load_models
from app.services.otp_service import cleanup_old_otps
from app.services.timscdr_sync_service import ensure_timscdr_seeded

settings = get_settings()


async def _otp_cleanup_loop():
    while True:
        await asyncio.sleep(3600)
        db = SessionLocal()
        try:
            cleanup_old_otps(db)
        except Exception:
            pass
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    except OSError:
        pass
    Base.metadata.create_all(bind=engine)
    load_models()
    db = SessionLocal()
    try:
        cleanup_old_otps(db)
        bootstrap_empty_database(db)
        ensure_timscdr_seeded(db)
    finally:
        db.close()
    cleanup_task = asyncio.create_task(_otp_cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="PlaceIQ API",
    description="AI Career Intelligence & Placement Prediction Platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(tpo.router, prefix="/api/v1")
app.include_router(students.router, prefix="/api/v1")
app.include_router(skills.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(resumes.router, prefix="/api/v1")
app.include_router(analyzer.router, prefix="/api/v1")
app.include_router(predictions.router, prefix="/api/v1")
app.include_router(roles.router, prefix="/api/v1")
app.include_router(roadmaps.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(applications.router, prefix="/api/v1")
app.include_router(quizzes.router, prefix="/api/v1")
app.include_router(interviews.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(common.router, prefix="/api/v1")
app.include_router(timscdr.router, prefix="/api/v1")


@app.get("/health")
@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.effective_env,
        "database": "postgres" if not settings.effective_database_url.startswith("sqlite") else "sqlite",
    }
