from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging_config import setup_logging, get_logger
from app.db.session import engine, Base
from app.modules.convert.router import router as convert_router
from app.modules.translate.router import router as translate_router
from app.modules.quiz.router import router as quiz_router
from app.modules.convert import models as convert_models  # noqa: F401
from app.modules.translate import models as translate_models  # noqa: F401
from app.modules.quiz import models as quiz_models  # noqa: F401

settings = get_settings()
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    # 启动时创建表（演示用；生产请使用 Alembic 迁移）
    Base.metadata.create_all(bind=engine)
    # best-effort add quiz_sets.show_seq for existing DBs
    try:
        from sqlalchemy import text
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE quiz_sets ADD COLUMN show_seq TINYINT(1) NOT NULL DEFAULT 0"
            ))
    except Exception:
        pass
    logger.info("Database tables ensured")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(convert_router, prefix=settings.API_PREFIX)
app.include_router(translate_router, prefix=settings.API_PREFIX)
app.include_router(quiz_router, prefix=settings.API_PREFIX)


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get(f"{settings.API_PREFIX}/config")
def public_config():
    """Frontend-facing runtime config (price, payment switch, etc.)."""
    s = get_settings()
    return {
        "app_name": s.APP_NAME,
        "app_version": s.APP_VERSION,
        "price_per_page": float(s.PRICE_PER_PAGE),
        "payment_enabled": bool(s.PAYMENT_ENABLED),
        "currency": "CNY",
        "currency_symbol": "¥",
    }
