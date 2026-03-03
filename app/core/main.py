from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings, get_app_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import init_db, close_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger = get_logger(__name__)
    logger.info("starting_application", version=get_app_settings().app.get("version", "0.1.0"))
    
    await init_db()
    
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

    from app.api import admin, feedback
    app.include_router(admin.router, prefix="/admin", tags=["admin"])
    app.include_router(feedback.router, prefix="/api/feedbacks", tags=["feedbacks"])
    
    if app_settings.metrics.get("enabled", True):
        from app.api import metrics
        app.include_router(metrics.router, tags=["metrics"])

    return app


app = create_app()


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
