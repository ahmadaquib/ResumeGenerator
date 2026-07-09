from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database.database import engine, Base
from app.backend.routers import auth, resumes, uploaded_resumes, customization, ats

# Import models so Base.metadata registers every table
import app.database.models  # noqa: F401

# ── Paths ────────────────────────────────────────────────────────────────────
_APP_DIR = Path(__file__).resolve().parent.parent        # → app/
_PROJECT_ROOT = _APP_DIR.parent                          # → ResumeGenerator/
UPLOAD_DIR = _PROJECT_ROOT / "uploads"
STATIC_DIR = _APP_DIR / "static"

UPLOAD_DIR.mkdir(exist_ok=True)


# ── Lifespan ─────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(application: FastAPI):
    """Create all tables on startup (no Alembic — fresh DB)."""
    Base.metadata.create_all(bind=engine)
    yield


# ── App factory ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Resume Builder API",
    description="Stateless FastAPI backend — JWT auth, WeasyPrint PDF, rule-based ATS.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static mounts
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Routers
app.include_router(auth.router)
app.include_router(resumes.router)
app.include_router(uploaded_resumes.router)
app.include_router(customization.router)
app.include_router(ats.router)


@app.get("/")
def root():
    return {"status": "healthy", "service": "Resume Builder API", "docs": "/docs"}
