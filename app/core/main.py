from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_app_settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.db import models  # noqa: F401 - needed for Base.metadata
from app.db.database import check_db_connection, close_db, ensure_pgvector, get_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger = get_logger(__name__)
    logger.info("starting_application", version=get_app_settings().app.get("version", "0.1.0"))

    await ensure_pgvector()

    from app.events.handlers import setup_event_handlers

    setup_event_handlers()

    # Строим BM25 индекс при старте
    try:
        from app.services.bm25_index import bm25_index
        await bm25_index.build_index()
    except Exception as e:
        logger.warning("bm25_index_build_failed", error=str(e))

    yield

    await close_db()
    logger.info("application_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app_settings = get_app_settings()

    app = FastAPI(
        title=app_settings.app.get("name", "Insomnia Feedback Analysis System"),
        version=app_settings.app.get("version", "0.1.0"),
        debug=settings.debug,
        lifespan=lifespan,
    )

    from app.api import admin

    app.include_router(admin.router, prefix="/admin", tags=["admin"])

    from app.api import search

    app.include_router(search.router, prefix="/api", tags=["search"])

    if app_settings.metrics.get("enabled", True):
        from app.api import metrics

        app.include_router(metrics.router, tags=["metrics"])

    return app


app = create_app()


@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_connected = await check_db_connection()
    if db_connected:
        return {"status": "healthy", "database": "connected"}
    return JSONResponse(
        status_code=503,
        content={"status": "unhealthy", "database": "disconnected"},
    )
