import asyncio
import signal
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_app_settings, get_settings
from app.core.correlation import generate_correlation_id, set_correlation_id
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
    if reranker_config.get("enabled", False) and get_settings().reranker_enabled:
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

    # Настраиваем graceful shutdown
    shutdown_event = asyncio.Event()

    def _handle_signal(sig, frame):
        logger.info("received_signal", signal=sig)
        shutdown_event.set()

    loop = asyncio.get_event_loop()
    loop.add_signal_handler(signal.SIGTERM, _handle_signal, signal.SIGTERM, None)
    loop.add_signal_handler(signal.SIGINT, _handle_signal, signal.SIGINT, None)

    yield

    logger.info("shutting_down")
    await close_db()
    logger.info("application_shutdown")


def add_correlation_middleware(app: FastAPI) -> None:
    """Добавляет middleware для correlation_id."""

    @app.middleware("http")
    async def correlation_middleware(request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID", generate_correlation_id())
        set_correlation_id(correlation_id)
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response


def add_cors_middleware(app: FastAPI) -> None:
    """Добавляет CORS middleware для доступа с других доменов."""
    from fastapi.middleware.cors import CORSMiddleware

    settings = get_app_settings()
    allow_origins = settings.cors_allowed_origins

    # По спецификации CORS, allow_origins=["*"] + allow_credentials=True запрещён.
    let_credentials = allow_origins != ["*"]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=let_credentials,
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

    add_correlation_middleware(app)
    add_cors_middleware(app)
    add_exception_handlers(app)

    from app.api import admin

    app.include_router(admin.router, prefix="/admin", tags=["admin"])

    from app.api import search

    app.include_router(search.router, prefix="/api/v1", tags=["search"])

    from app.api import feedback

    app.include_router(feedback.router, prefix="/api/v1", tags=["feedback"])

    from app.api import chunks

    app.include_router(chunks.router, prefix="/api/v1", tags=["chunks"])

    from slowapi import _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded

    from app.api.admin_api import limiter

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    from app.api import admin_api

    app.include_router(admin_api.router)

    if app_settings.metrics.get("enabled", True):
        from app.api import metrics

        app.include_router(metrics.router, tags=["metrics"])

    return app


app = create_app()


@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_connected = await check_db_connection()

    redis_connected = False
    try:
        from app.core.config import get_settings

        settings = get_settings()
        import redis.asyncio as aredis

        r = aredis.from_url(settings.redis_url)
        await r.ping()
        redis_connected = True
        await r.aclose()
    except Exception:
        redis_connected = False

    all_ok = db_connected and redis_connected
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={
            "status": "healthy" if all_ok else "unhealthy",
            "database": "connected" if db_connected else "disconnected",
            "redis": "connected" if redis_connected else "disconnected",
        },
    )


@app.get("/ready")
async def readiness_check():
    return {"status": "ready"}
