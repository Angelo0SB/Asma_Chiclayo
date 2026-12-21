from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
import pandas as pd
from sqlalchemy.orm import Session

from app.api.v1.helpers import lima_today, row_to_daily_item, row_to_weekly_item
from app.db.session import get_db
from app.ml.model_registry import model_registry
from app.ml.predictor import (
    cargar_registros_completos_df,
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
)
from app.schemas.api_schemas import (
    DailyPredictionsResponseOut,
    WeeklyPredictionsResponseOut,
)

router = APIRouter(tags=["Predicciones"])


@router.get(
    "/predictions/daily",
    response_model=DailyPredictionsResponseOut,
    summary="Pronóstico diario LightGBM Poisson con soporte autoregresivo",
)
def get_daily_predictions(
    days: int = Query(default=7, ge=1, le=30, description="Horizonte de días a devolver."),
    start_date: date | None = Query(
        default=None,
        description="Fecha inicial opcional (YYYY-MM-DD). Por defecto hoy en Lima.",
    ),
    db: Session = Depends(get_db),
) -> DailyPredictionsResponseOut:
    assert model_registry.contrato_diario is not None
    df_raw = cargar_registros_completos_df(db)
    serie_d = generar_serie_predicciones_diarias(df_raw, registry=model_registry)
    if serie_d.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen suficientes datos diarios para emitir predicciones.",
        )

    fechas_d = pd.to_datetime(serie_d["fecha"]).dt.date
    fecha_inicio = start_date or lima_today()

    if start_date is None and fecha_inicio > fechas_d.iloc[-1]:
        seleccion = serie_d.tail(days)
    else:
        fecha_fin_esperada = fecha_inicio + timedelta(days=days - 1)
        seleccion = serie_d[
            (fechas_d >= fecha_inicio) & (fechas_d <= fecha_fin_esperada)
        ]

    if seleccion.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"No hay predicciones diarias disponibles desde {fecha_inicio.isoformat()} "
                f"(rango disponible hasta {fechas_d.iloc[-1].isoformat()})."
            ),
        )

    items = [row_to_daily_item(r) for _, r in seleccion.iterrows()]
    return DailyPredictionsResponseOut(
        modelo="LightGBM Poisson (Doble Escala)",
        corte_calibrado_f1=model_registry.contrato_diario.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_diario.umbral_alerta_p75,
        fecha_inicio=items[0].fecha,
        fecha_fin=items[-1].fecha,
        total_dias=len(items),
        predicciones=items,
    )


@router.get(
    "/predictions/weekly",
    response_model=WeeklyPredictionsResponseOut,
    summary="Predicción semanal por Semana Epidemiológica (W-SUN)",
)
def get_weekly_predictions(
    weeks: int = Query(
        default=12,
        ge=1,
        le=104,
        description="Cantidad de semanas epidemiológicas W-SUN recientes a devolver.",
    ),
    db: Session = Depends(get_db),
) -> WeeklyPredictionsResponseOut:
    assert model_registry.contrato_semanal is not None
    df_raw = cargar_registros_completos_df(db)
    serie_w = generar_serie_predicciones_semanales(df_raw, registry=model_registry)
    if serie_w.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen suficientes semanas epidemiológicas completas para predecir.",
        )

    seleccion = serie_w.tail(weeks)
    items = [row_to_weekly_item(r) for _, r in seleccion.iterrows()]
    return WeeklyPredictionsResponseOut(
        modelo="LightGBM Poisson (Doble Escala)",
        corte_calibrado_f1=model_registry.contrato_semanal.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_semanal.umbral_alerta_p75,
        total_semanas=len(items),
        predicciones=items,
    )
