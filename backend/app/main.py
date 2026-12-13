from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import agents, approvals, audit, auth, content, learning, media, org, qc, tasks
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.services import telegram_bot


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    stop_bot = telegram_bot.start(SessionLocal)
    yield
    stop_bot.set()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    version="0.3.0",
    description="Modular Monolith Core Platform & Media Pilot API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(org.router)
app.include_router(tasks.router)
app.include_router(approvals.router)
app.include_router(agents.router)
app.include_router(audit.router)
app.include_router(media.router)
app.include_router(content.router)
app.include_router(qc.router)
app.include_router(learning.router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health and database connectivity status."""
    db_status = "unknown"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"

    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "database": db_status,
        "ai_provider": settings.anthropic_model if settings.anthropic_api_key else "deterministic-local",
    }
