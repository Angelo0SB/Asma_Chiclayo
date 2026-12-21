from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.helpers import lima_today, row_to_daily_item, row_to_weekly_item
from app.core.config import get_settings
from app.db.models import EtlSyncLog, TipoEtl
from app.db.session import get_db
from app.ml.model_registry import model_registry
from app.ml.predictor import (
    cargar_registros_completos_df,
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
    obtener_ultima_fecha_oficial,
)
from app.schemas.api_schemas import (
    CondicionesAmbientalesOut,
    DashboardSummaryOut,
    EstadoDatosOut,
)

router = APIRouter(tags=["Tablero Epidemiológico"])


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummaryOut,
    summary="Resumen ejecutivo de alerta temprana en doble escala (GERESA Chiclayo)",
)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryOut:
    settings = get_settings()
    df_raw = cargar_registros_completos_df(db)
    if df_raw.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen registros diarios cargados en la base de datos.",
        )

    serie_d = generar_serie_predicciones_diarias(df_raw, registry=model_registry)
    serie_w = generar_serie_predicciones_semanales(df_raw, registry=model_registry)
    if serie_d.empty:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No hay suficientes registros diarios válidos para generar predicciones.",
        )

    hoy_lima = lima_today()
    fechas_d = pd.to_datetime(serie_d["fecha"]).dt.date
    fecha_max_clima = fechas_d.iloc[-1]

    if hoy_lima in set(fechas_d):
        fecha_ref = hoy_lima
    else:
        fecha_ref = fecha_max_clima

    idx_hoy = int(serie_d.index[fechas_d == fecha_ref][-1])
    row_hoy = serie_d.loc[idx_hoy]
    hoy_item = row_to_daily_item(row_hoy)

    fecha_manana = fecha_ref + timedelta(days=1)
    manana_rows = serie_d[fechas_d == fecha_manana]
    manana_item = row_to_daily_item(manana_rows.iloc[0]) if not manana_rows.empty else None

    pronostico_df = serie_d[
        (fechas_d >= fecha_ref) & (fechas_d <= fecha_ref + timedelta(days=6))
    ]
    if len(pronostico_df) < 2 and fecha_ref == fecha_max_clima:
        pronostico_df = serie_d.tail(7)
    pronostico_7 = [row_to_daily_item(r) for _, r in pronostico_df.iterrows()]

    # Semana epidemiológica W-SUN en curso o más reciente disponible
    semana_item = None
    if not serie_w.empty:
        fechas_w = pd.to_datetime(serie_w["fecha"]).dt.date
        dias_hasta_domingo = (6 - fecha_ref.weekday()) % 7
        domingo_actual = fecha_ref + timedelta(days=dias_hasta_domingo)
        match_w = serie_w[fechas_w == domingo_actual]
        if not match_w.empty:
            semana_item = row_to_weekly_item(match_w.iloc[0])
        else:
            semana_item = row_to_weekly_item(serie_w.iloc[-1])

    # Condiciones ambientales exactas del día de referencia desde daily_records
    raw_fechas = pd.to_datetime(df_raw["fecha"]).dt.date
    raw_ref = df_raw[raw_fechas == fecha_ref].iloc[-1]
    pm25_val = float(raw_ref["PM2.5_mean"])
    condiciones = CondicionesAmbientalesOut(
        fecha=fecha_ref,
        pm25_mean=round(pm25_val, 4),
        pm25_max=round(float(raw_ref["PM2.5_max"]), 4),
        pm25_min=round(float(raw_ref["PM2.5_min"]), 4),
        pm25_supera_oms_15=bool(pm25_val > 15.0),
        so2_mean=round(float(raw_ref["SO2_mean"]), 4),
        so2_max=round(float(raw_ref["SO2_max"]), 4),
        so2_min=round(float(raw_ref["SO2_min"]), 4),
        temp_mean=round(float(raw_ref["Temp_mean"]), 4),
        temp_max=round(float(raw_ref["Temp_max"]), 4),
        temp_min=round(float(raw_ref["Temp_min"]), 4),
        dtr=round(float(raw_ref["DTR"]), 4),
        humedad_mean=round(float(raw_ref["Humedad_mean"]), 4),
        humedad_max=round(float(raw_ref["Humedad_max"]), 4),
        humedad_min=round(float(raw_ref["Humedad_min"]), 4),
        fuente_clima=str(raw_ref["fuente_clima"]),
    )

    ultima_oficial = obtener_ultima_fecha_oficial(df_raw)
    ultimo_sync = db.scalar(
        select(EtlSyncLog)
        .where(EtlSyncLog.tipo == TipoEtl.OPEN_METEO)
        .order_by(EtlSyncLog.id.desc())
        .limit(1)
    )
    ultimo_sync_minsa = db.scalar(
        select(EtlSyncLog)
        .where(EtlSyncLog.tipo == TipoEtl.MINSA_ZIP)
        .order_by(EtlSyncLog.id.desc())
        .limit(1)
    )

    estado_datos = EstadoDatosOut(
        total_registros_diarios=int(len(df_raw)),
        ultima_fecha_asma_oficial=ultima_oficial,
        ultima_fecha_clima=raw_fechas.iloc[-1],
        dias_sin_dato_oficial_hoy=hoy_item.dias_sin_dato_oficial,
        ultima_sincronizacion_clima=ultimo_sync.ejecutado_en if ultimo_sync else None,
        estado_ultima_sincronizacion=ultimo_sync.estado if ultimo_sync else None,
        ultima_sincronizacion_minsa=(
            ultimo_sync_minsa.ejecutado_en if ultimo_sync_minsa else None
        ),
        estado_ultima_sincronizacion_minsa=(
            ultimo_sync_minsa.estado if ultimo_sync_minsa else None
        ),
    )

    return DashboardSummaryOut(
        fecha_referencia=fecha_ref,
        zona_horaria=settings.TZ,
        modelo_activo="LightGBM Poisson (Doble Escala)",
        estado_datos=estado_datos,
        hoy=hoy_item,
        manana=manana_item,
        semana_epidemiologica_actual=semana_item,
        pronostico_7_dias=pronostico_7,
        condiciones_ambientales_chiclayo=condiciones,
    )
