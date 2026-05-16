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
        from app.services.bm25_index import get_bm25_index

        await get_bm25_index()
    except Exception as e:
        logger.warning("bm25_index_build_failed", error=str(e))

    # Инициализация реранкера
    reranker = None
    reranker_config = get_app_settings().reranker
    if reranker_config.get("enabled", False):
        try:
            model_name = reranker_config.get("model_name", "ms-marco-MiniLM-L-12-v2")
            max_length = reranker_config.get("max_length", 512)
            device = reranker_config.get("device", "cpu")

            if "MiniLM" in model_name or model_name in (
                "ms-marco-MiniLM-L-12-v2",
                "ms-marco-TinyBERT-L-2-v2",
            ):
                from app.services.reranker.flashrank_reranker import FlashRankReranker

                reranker = FlashRankReranker(model_name=model_name, max_length=max_length)
            elif "DiTy" in model_name or "russian" in model_name:
                from app.services.reranker.dity_reranker import DiTyReranker

                reranker = DiTyReranker(model_name=model_name, max_length=max_length, device=device)
            else:
                logger.warning("unknown_reranker_model", model=model_name)

            logger.info("reranker_loaded", model=model_name, backend=reranker.__class__.__name__)
        except Exception as e:
            logger.error("reranker_load_failed", error=str(e))

    app.state.reranker = reranker

    yield

    await close_db()
    logger.info("application_shutdown")


def add_cors_middleware(app: FastAPI) -> None:
    """Добавляет CORS middleware для доступа с других доменов."""
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def add_exception_handlers(app: FastAPI) -> None:
    """Регистрирует глобальные обработчики исключений."""
    from app.db.exceptions import DatabaseNotFoundError
    from app.llm.exceptions import LLMError

    @app.exception_handler(DatabaseNotFoundError)
    async def database_not_found_handler(request, exc: DatabaseNotFoundError):
        return JSONResponse(
            status_code=404,
            content={"detail": str(exc), "error_code": "NOT_FOUND"},
        )

    @app.exception_handler(LLMError)
    async def llm_error_handler(request, exc: LLMError):
        return JSONResponse(
            status_code=502,
            content={"detail": str(exc), "error_code": "LLM_ERROR"},
        )

    from fastapi.exceptions import RequestValidationError

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"detail": exc.errors(), "error_code": "VALIDATION_ERROR"},
        )


def create_app() -> FastAPI:
    settings = get_settings()
    app_settings = get_app_settings()

    app = FastAPI(
        title=app_settings.app.get("name", "Insomnia Feedback Analysis System"),
        version=app_settings.app.get("version", "0.1.0"),
        debug=settings.debug,
        lifespan=lifespan,
    )

    add_cors_middleware(app)
    add_exception_handlers(app)

    from app.api import admin

    app.include_router(admin.router, prefix="/admin", tags=["admin"])

    from app.api import search

    app.include_router(search.router, prefix="/api", tags=["search"])

    from app.api import feedback

    app.include_router(feedback.router, prefix="/api", tags=["feedback"])

    from app.api import chunks

    app.include_router(chunks.router, prefix="/api", tags=["chunks"])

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
