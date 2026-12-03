import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import Base, engine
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
    recruiter,
    resumes,
    roadmaps,
    roles,
    skills,
    students,
)
from app.services.ml_service import load_models

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    load_models()
    yield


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
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router, prefix="/api/v1")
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
app.include_router(admin.router, prefix="/api/v1")
app.include_router(recruiter.router, prefix="/api/v1")
app.include_router(quizzes.router, prefix="/api/v1")
app.include_router(interviews.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(common.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}
