from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.cases import router as cases_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.explain import router as explain_router
from app.api.v1.health import router as health_router
from app.api.v1.history import router as history_router
from app.api.v1.predictions import router as predictions_router
from app.api.v1.simulate import router as simulate_router
from app.api.v1.sync import router as sync_router
from app.core.config import get_settings
from app.db.seed import seed_daily_records
from app.db.session import init_db
from app.ml.model_registry import model_registry
from app.services.scheduler_service import create_etl_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Inicializa una sola vez en memoria los dos modelos LightGBM Poisson validando
    su contrato de columnas contra metadata_modelos_app.json, verifica el esquema
    MariaDB y ejecuta la semilla histórica idempotente si está habilitada.
    """
    settings = get_settings()
    model_registry.load(settings=settings)
    app.state.model_registry = model_registry

    try:
        init_db()
        if settings.AUTO_SEED_ON_STARTUP:
            seed_daily_records()
    except Exception as exc:
        logger.error(
            "Error al inicializar esquema o semilla en MariaDB durante el arranque: %s",
            exc,
        )

    scheduler = None
    if settings.ENABLE_SCHEDULER:
        scheduler = create_etl_scheduler()
        scheduler.start()
        logger.info(
            "APScheduler iniciado (zona horaria %s): Open-Meteo (%02d:%02d) y MINSA (%02d:%02d).",
            settings.TZ,
            settings.SCHEDULER_WEATHER_CRON_HOUR,
            settings.SCHEDULER_WEATHER_CRON_MINUTE,
            settings.SCHEDULER_MINSA_CRON_HOUR,
            settings.SCHEDULER_MINSA_CRON_MINUTE,
        )
    app.state.scheduler = scheduler

    try:
        yield
    finally:
        if scheduler is not None and scheduler.running:
            scheduler.shutdown(wait=False)
            logger.info("APScheduler detenido correctamente.")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Plataforma de alerta temprana epidemiológica en doble escala temporal "
            "(Diaria y Semana Epidemiológica W-SUN) para estimar emergencias por "
            "crisis de asma (CIE-10: J45 y J46) en la provincia de Chiclayo, "
            "Lambayeque, Perú."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router, prefix=settings.API_V1_PREFIX)
    application.include_router(dashboard_router, prefix=settings.API_V1_PREFIX)
    application.include_router(predictions_router, prefix=settings.API_V1_PREFIX)
    application.include_router(history_router, prefix=settings.API_V1_PREFIX)
    application.include_router(explain_router, prefix=settings.API_V1_PREFIX)
    application.include_router(simulate_router, prefix=settings.API_V1_PREFIX)
    application.include_router(sync_router, prefix=settings.API_V1_PREFIX)
    application.include_router(cases_router, prefix=settings.API_V1_PREFIX)
    return application


app = create_app()
