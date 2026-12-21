import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.etl_locks import (
    MINSA_SYNC_LOCK,
    WEATHER_SYNC_LOCK,
    try_acquire_lock,
)
from app.services.minsa_etl_service import MinsaEtlService
from app.services.open_meteo_service import OpenMeteoService

logger = logging.getLogger(__name__)


def job_sync_open_meteo_daily() -> None:
    """Tarea programada diaria de sincronización climática y calidad del aire (Open-Meteo)."""
    with try_acquire_lock(WEATHER_SYNC_LOCK) as acquired:
        if not acquired:
            logger.warning(
                "Tarea programada Open-Meteo omitida: ya existe una sincronización climática activa."
            )
            return
        with SessionLocal() as db:
            try:
                res = OpenMeteoService().sync_weather(db=db)
                logger.info(
                    "Tarea programada Open-Meteo finalizada: %s",
                    res.get("mensaje", res.get("estado")),
                )
            except Exception as exc:  # pragma: no cover - protección del hilo scheduler
                logger.exception(
                    "Error en tarea programada Open-Meteo: %s", exc
                )


def job_sync_minsa_daily() -> None:
    """Tarea programada de madrugada para verificar e ingestar el cubo oficial MINSA."""
    with try_acquire_lock(MINSA_SYNC_LOCK) as acquired:
        if not acquired:
            logger.warning(
                "Tarea programada MINSA omitida: ya existe una sincronización MINSA activa."
            )
            return
        with SessionLocal() as db:
            try:
                res = MinsaEtlService().sync_minsa(db=db, force=False)
                logger.info(
                    "Tarea programada MINSA finalizada: %s",
                    res.get("mensaje", res.get("estado")),
                )
            except Exception as exc:  # pragma: no cover - protección del hilo scheduler
                logger.exception(
                    "Error en tarea programada MINSA: %s", exc
                )


def create_etl_scheduler() -> BackgroundScheduler:
    """Crea y configura el scheduler diario en zona horaria America/Lima."""
    settings = get_settings()
    tz = ZoneInfo(settings.TZ)
    scheduler = BackgroundScheduler(
        timezone=tz,
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 3600,
        },
    )

    scheduler.add_job(
        job_sync_open_meteo_daily,
        trigger=CronTrigger(
            hour=settings.SCHEDULER_WEATHER_CRON_HOUR,
            minute=settings.SCHEDULER_WEATHER_CRON_MINUTE,
            timezone=tz,
        ),
        id="sync_open_meteo_daily",
        name="Sincronización diaria de clima y calidad del aire (Open-Meteo)",
        replace_existing=True,
    )

    scheduler.add_job(
        job_sync_minsa_daily,
        trigger=CronTrigger(
            hour=settings.SCHEDULER_MINSA_CRON_HOUR,
            minute=settings.SCHEDULER_MINSA_CRON_MINUTE,
            timezone=tz,
        ),
        id="sync_minsa_daily",
        name="Sincronización nocturna del cubo oficial de emergencias (MINSA)",
        replace_existing=True,
    )
    return scheduler
