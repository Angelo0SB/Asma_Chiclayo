import logging
import math

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.helpers import lima_today
from app.db.models import EscalaPrediccion, EtlSyncLog, TipoEtl
from app.db.session import get_db
from app.ml.explainer import shap_explainer
from app.ml.model_registry import model_registry
from app.ml.predictor import (
    cargar_registros_completos_df,
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
    registrar_prediccion_en_log,
)
from app.schemas.api_schemas import (
    EtlSyncLogItemOut,
    EtlSyncLogsPaginatedOut,
    SyncMinsaRequestIn,
    SyncMinsaResponseOut,
    SyncWeatherRequestIn,
    SyncWeatherResponseOut,
)
from app.services.etl_locks import (
    MINSA_SYNC_LOCK,
    WEATHER_SYNC_LOCK,
    try_acquire_lock,
)
from app.services.minsa_etl_service import MinsaEtlService
from app.services.open_meteo_service import OpenMeteoService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Sincronización ETL"])


def _registrar_instantanea_predicciones(db: Session) -> None:
    """Registra instantánea operativa actual (diaria y semanal) en predictions_log."""
    try:
        df_raw = cargar_registros_completos_df(db)
        hoy = lima_today()

        serie_d = generar_serie_predicciones_diarias(df_raw, registry=model_registry)
        if not serie_d.empty and model_registry.contrato_diario is not None:
            fechas_d = pd.to_datetime(serie_d["fecha"]).dt.date
            row_df = serie_d[fechas_d == hoy]
            if row_df.empty:
                row_df = serie_d.tail(1)
            row = row_df.iloc[0]
            shap_d = shap_explainer.explicar(
                X_row=row_df.loc[:, list(model_registry.contrato_diario.features)],
                escala="DIARIA",
                prediccion=float(row["prediccion"]),
                top_n=8,
                registry=model_registry,
            )
            registrar_prediccion_en_log(
                db=db,
                escala=EscalaPrediccion.DIARIA,
                fecha_objetivo=pd.Timestamp(row["fecha"]).date(),
                prediccion=float(row["prediccion"]),
                alerta_activa=bool(row["alerta_activa"]),
                nivel_riesgo=str(row["nivel_riesgo"]),
                modo_inercia=str(row["modo_inercia"]),
                shap_payload=shap_d,
            )

        serie_w = generar_serie_predicciones_semanales(df_raw, registry=model_registry)
        if not serie_w.empty and model_registry.contrato_semanal is not None:
            row_w_df = serie_w.tail(1)
            row_w = row_w_df.iloc[0]
            shap_w = shap_explainer.explicar(
                X_row=row_w_df.loc[:, list(model_registry.contrato_semanal.features)],
                escala="SEMANAL",
                prediccion=float(row_w["prediccion"]),
                top_n=8,
                registry=model_registry,
            )
            registrar_prediccion_en_log(
                db=db,
                escala=EscalaPrediccion.SEMANAL,
                fecha_objetivo=pd.Timestamp(row_w["fecha"]).date(),
                prediccion=float(row_w["prediccion"]),
                alerta_activa=bool(row_w["alerta_activa"]),
                nivel_riesgo=str(row_w["nivel_riesgo"]),
                modo_inercia=str(row_w["modo_inercia"]),
                shap_payload=shap_w,
            )
    except Exception as exc:
        logger.warning(
            "No se pudo registrar bitácora en predictions_log tras sincronización: %s",
            exc,
        )


@router.post(
    "/sync/weather",
    response_model=SyncWeatherResponseOut,
    summary="Sincroniza meteorología y calidad del aire desde Open-Meteo (Chiclayo)",
)
def sync_weather_endpoint(
    payload: SyncWeatherRequestIn | None = Body(default=None),
    db: Session = Depends(get_db),
) -> SyncWeatherResponseOut:
    req = payload or SyncWeatherRequestIn()
    with try_acquire_lock(WEATHER_SYNC_LOCK) as acquired:
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe una sincronización de Open-Meteo en ejecución.",
            )
        service = OpenMeteoService()
        try:
            resultado = service.sync_weather(
                db=db,
                start_date=req.start_date,
                forecast_days_ahead=req.forecast_days_ahead,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"No se pudo completar la sincronización con Open-Meteo: {exc}",
            ) from exc

        _registrar_instantanea_predicciones(db)
        return SyncWeatherResponseOut(**resultado)


@router.post(
    "/sync/minsa",
    response_model=SyncMinsaResponseOut,
    summary="Descarga e ingesta el cubo oficial de emergencias MINSA (CIE-10 J45–J46)",
)
def sync_minsa_endpoint(
    force: bool | None = Query(
        default=None,
        description="Si es true, fuerza el reproceso aunque el SHA-256 del cubo MINSA no haya cambiado.",
    ),
    payload: SyncMinsaRequestIn | None = Body(default=None),
    db: Session = Depends(get_db),
) -> SyncMinsaResponseOut:
    effective_force = (
        bool(force) if force is not None else (payload.force if payload else False)
    )
    with try_acquire_lock(MINSA_SYNC_LOCK) as acquired:
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe una sincronización del cubo MINSA en ejecución.",
            )
        service = MinsaEtlService()
        try:
            resultado = service.sync_minsa(db=db, force=effective_force)
        except Exception as exc:
            err_text = str(exc)
            detail = (
                err_text
                if err_text.startswith("El servidor externo de MINSA REUNIS")
                else f"No se pudo completar la actualización desde MINSA REUNIS: {err_text}"
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=detail,
            ) from exc

        if not resultado.get("omitido_por_hash", False):
            _registrar_instantanea_predicciones(db)

        return SyncMinsaResponseOut(**resultado)


@router.get(
    "/sync/logs",
    response_model=EtlSyncLogsPaginatedOut,
    summary="Historial paginado de sincronizaciones ETL (MINSA y Open-Meteo)",
)
def get_sync_logs(
    page: int = Query(default=1, ge=1, description="Número de página (base 1)."),
    page_size: int = Query(
        default=20, ge=1, le=100, description="Cantidad de registros por página."
    ),
    tipo: TipoEtl | None = Query(
        default=None,
        description="Filtro opcional por origen ETL ('MINSA_ZIP' u 'OPEN_METEO').",
    ),
    db: Session = Depends(get_db),
) -> EtlSyncLogsPaginatedOut:
    count_stmt = select(func.count()).select_from(EtlSyncLog)
    query_stmt = select(EtlSyncLog).order_by(EtlSyncLog.id.desc())

    if tipo is not None:
        count_stmt = count_stmt.where(EtlSyncLog.tipo == tipo)
        query_stmt = query_stmt.where(EtlSyncLog.tipo == tipo)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    rows = db.scalars(query_stmt.offset(offset).limit(page_size)).all()

    items = [
        EtlSyncLogItemOut(
            id=row.id,
            tipo=row.tipo.value,
            estado=row.estado,
            sha256=row.sha256,
            filas_procesadas=row.filas_procesadas,
            detalle=row.detalle,
            ejecutado_en=row.ejecutado_en,
        )
        for row in rows
    ]

    return EtlSyncLogsPaginatedOut(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )
