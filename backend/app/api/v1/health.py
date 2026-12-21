from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import DailyRecord
from app.db.session import get_db
from app.ml.model_registry import model_registry

router = APIRouter(tags=["Salud del Sistema"])


@router.get(
    "/health",
    summary="Estado operativo de MariaDB, semilla histórica y modelos LightGBM",
)
def get_health(
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Reporta la conectividad con MariaDB 10.6, el total de registros cargados
    en daily_records y el estado de los dos modelos LightGBM Poisson en memoria.
    """
    settings = get_settings()
    lima_tz = ZoneInfo(settings.TZ)

    db_connected = False
    db_version: str | None = None
    db_dialect = "MariaDB"
    records_count = 0
    min_date: str | None = None
    max_date: str | None = None
    db_error: str | None = None

    try:
        db.execute(text("SELECT 1"))
        db_connected = True
        dialect_name = db.get_bind().dialect.name
        if dialect_name in {"mysql", "mariadb"}:
            db_dialect = "MariaDB"
            db_version = str(db.scalar(text("SELECT VERSION()")))
        elif dialect_name == "sqlite":
            db_dialect = "SQLite"
            db_version = str(db.scalar(text("SELECT sqlite_version()")))
        else:
            db_dialect = dialect_name

        row_stats = db.execute(
            select(
                func.count(DailyRecord.fecha),
                func.min(DailyRecord.fecha),
                func.max(DailyRecord.fecha),
            )
        ).one()
        records_count = int(row_stats[0] or 0)
        min_date = str(row_stats[1]) if row_stats[1] is not None else None
        max_date = str(row_stats[2]) if row_stats[2] is not None else None
    except Exception as exc:  # pragma: no cover - diagnóstico controlado
        db_connected = False
        db_error = str(exc)

    models_loaded = model_registry.is_loaded
    contrato_d = model_registry.contrato_diario
    contrato_w = model_registry.contrato_semanal

    healthy = db_connected and models_loaded
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    payload: dict[str, Any] = {
        "estado": "operativo" if healthy else "degradado",
        "servicio": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "zona_horaria": settings.TZ,
        "timestamp": datetime.now(lima_tz).isoformat(),
        "base_datos": {
            "motor": db_dialect,
            "conectado": db_connected,
            "version": db_version,
            "registros_diarios_cargados": records_count,
            "rango_fechas": {
                "fecha_min": min_date,
                "fecha_max": max_date,
            },
        },
        "modelos_activos": {
            "cargados": models_loaded,
            "arquitectura": model_registry.arquitectura
            or "LightGBM Regressor (objective='poisson')",
            "escala_diaria": {
                "activo": bool(
                    models_loaded and model_registry.modelo_diario is not None
                ),
                "archivo": contrato_d.archivo_modelo if contrato_d else None,
                "n_features": contrato_d.n_features if contrato_d else 0,
                "corte_calibrado_f1": (
                    contrato_d.corte_calibrado_f1 if contrato_d else None
                ),
                "umbral_alerta_p75": (
                    contrato_d.umbral_alerta_p75 if contrato_d else None
                ),
            },
            "escala_semanal": {
                "activo": bool(
                    models_loaded and model_registry.modelo_semanal is not None
                ),
                "archivo": contrato_w.archivo_modelo if contrato_w else None,
                "n_features": contrato_w.n_features if contrato_w else 0,
                "corte_calibrado_f1": (
                    contrato_w.corte_calibrado_f1 if contrato_w else None
                ),
                "umbral_alerta_p75": (
                    contrato_w.umbral_alerta_p75 if contrato_w else None
                ),
            },
        },
    }
    if db_error:
        payload["base_datos"]["detalle_error"] = db_error
    return payload
