from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
import pandas as pd
from sqlalchemy.orm import Session

from app.api.v1.helpers import lima_today
from app.db.session import get_db
from app.ml.model_registry import model_registry
from app.ml.predictor import (
    cargar_registros_completos_df,
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
)
from app.schemas.api_schemas import (
    HistoryDailyItemOut,
    HistoryDailyResponseOut,
    HistoryWeeklyItemOut,
    HistoryWeeklyResponseOut,
)

router = APIRouter(tags=["Histórico Epidemiológico"])


@router.get(
    "/history/daily",
    response_model=HistoryDailyResponseOut,
    summary="Serie histórica diaria real vs. predicha (conservando 2020 para auditoría visual)",
)
def get_daily_history(
    start_date: date | None = Query(
        default=None, description="Fecha inicial opcional (YYYY-MM-DD)."
    ),
    end_date: date | None = Query(
        default=None, description="Fecha final opcional (YYYY-MM-DD)."
    ),
    include_2020: bool = Query(
        default=True,
        description="Incluir registros del año 2020 marcados como excluidos de modelado.",
    ),
    db: Session = Depends(get_db),
) -> HistoryDailyResponseOut:
    df_raw = cargar_registros_completos_df(db)
    if df_raw.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay registros históricos cargados en MariaDB.",
        )

    raw_fechas = pd.to_datetime(df_raw["fecha"]).dt.date
    resolved_end = end_date or min(lima_today(), raw_fechas.iloc[-1])
    resolved_start = start_date or (resolved_end - timedelta(days=364))

    if resolved_start > resolved_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date no puede ser posterior a end_date.",
        )

    serie_d = generar_serie_predicciones_diarias(df_raw, registry=model_registry)
    pred_map: dict[date, pd.Series] = {}
    if not serie_d.empty:
        for _, r in serie_d.iterrows():
            pred_map[pd.Timestamp(r["fecha"]).date()] = r

    mask = (raw_fechas >= resolved_start) & (raw_fechas <= resolved_end)
    if not include_2020:
        mask &= pd.to_datetime(df_raw["fecha"]).dt.year != 2020

    df_sub = df_raw.loc[mask].copy()
    items: list[HistoryDailyItemOut] = []
    for _, raw in df_sub.iterrows():
        f_dt = pd.Timestamp(raw["fecha"]).date()
        is_2020 = f_dt.year == 2020
        pred_row = None if is_2020 else pred_map.get(f_dt)
        asma_val = raw["Asma"]
        items.append(
            HistoryDailyItemOut(
                fecha=f_dt,
                asma_real=int(asma_val) if pd.notna(asma_val) else None,
                prediccion=(
                    round(float(pred_row["prediccion"]), 4)
                    if pred_row is not None
                    else None
                ),
                alerta_activa=(
                    bool(pred_row["alerta_activa"])
                    if pred_row is not None
                    else None
                ),
                nivel_riesgo=(
                    str(pred_row["nivel_riesgo"])
                    if pred_row is not None
                    else None
                ),
                modo_inercia=(
                    str(pred_row["modo_inercia"])
                    if pred_row is not None
                    else None
                ),
                dias_sin_dato_oficial=(
                    int(pred_row["dias_sin_dato_oficial"])
                    if pred_row is not None
                    else None
                ),
                excluido_modelado_covid19=is_2020,
                fuente_asma=str(raw["fuente_asma"]),
                fuente_clima=str(raw["fuente_clima"]),
                pm25_mean=round(float(raw["PM2.5_mean"]), 4),
                pm25_max=round(float(raw["PM2.5_max"]), 4),
                so2_mean=round(float(raw["SO2_mean"]), 4),
                temp_mean=round(float(raw["Temp_mean"]), 4),
                temp_min=round(float(raw["Temp_min"]), 4),
                dtr=round(float(raw["DTR"]), 4),
                humedad_mean=round(float(raw["Humedad_mean"]), 4),
            )
        )

    return HistoryDailyResponseOut(
        modelo="LightGBM Poisson (Doble Escala)",
        fecha_inicio=resolved_start,
        fecha_fin=resolved_end,
        total_registros=len(items),
        registros=items,
    )


@router.get(
    "/history/weekly",
    response_model=HistoryWeeklyResponseOut,
    summary="Serie histórica semanal W-SUN real vs. predicha",
)
def get_weekly_history(
    start_date: date | None = Query(
        default=None, description="Fecha inicial opcional de domingo W-SUN (YYYY-MM-DD)."
    ),
    end_date: date | None = Query(
        default=None, description="Fecha final opcional de domingo W-SUN (YYYY-MM-DD)."
    ),
    db: Session = Depends(get_db),
) -> HistoryWeeklyResponseOut:
    df_raw = cargar_registros_completos_df(db)
    serie_w = generar_serie_predicciones_semanales(df_raw, registry=model_registry)
    if serie_w.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen semanas epidemiológicas W-SUN suficientes.",
        )

    fechas_w = pd.to_datetime(serie_w["fecha"]).dt.date
    mask = pd.Series(True, index=serie_w.index)
    if start_date is not None:
        mask &= fechas_w >= start_date
    if end_date is not None:
        mask &= fechas_w <= end_date

    sub = serie_w.loc[mask]
    semanas: list[HistoryWeeklyItemOut] = []
    for _, r in sub.iterrows():
        f_dom = pd.Timestamp(r["fecha"]).date()
        iso = f_dom.isocalendar()
        asma_val = r["Asma"]
        semanas.append(
            HistoryWeeklyItemOut(
                fecha_domingo=f_dom,
                semana_iso=int(iso.week),
                anio_iso=int(iso.year),
                asma_real_semanal=int(asma_val) if pd.notna(asma_val) else None,
                asma_dias_observados=int(r["asma_dias_observados"]),
                prediccion=round(float(r["prediccion"]), 4),
                alerta_activa=bool(r["alerta_activa"]),
                nivel_riesgo=str(r["nivel_riesgo"]),
                modo_inercia=str(r["modo_inercia"]),
                dias_sin_dato_oficial=int(r["dias_sin_dato_oficial"]),
                pm25_mean=round(float(r["PM2.5_mean"]), 4),
                pm25_max=round(float(r["PM2.5_max"]), 4),
                so2_mean=round(float(r["SO2_mean"]), 4),
                temp_mean=round(float(r["Temp_mean"]), 4),
                dtr=round(float(r["DTR"]), 4),
                humedad_mean=round(float(r["Humedad_mean"]), 4),
            )
        )

    return HistoryWeeklyResponseOut(
        modelo="LightGBM Poisson (Doble Escala)",
        fecha_inicio=semanas[0].fecha_domingo if semanas else start_date,
        fecha_fin=semanas[-1].fecha_domingo if semanas else end_date,
        total_semanas=len(semanas),
        semanas=semanas,
    )
