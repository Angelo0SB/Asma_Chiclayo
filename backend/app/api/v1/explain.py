from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
import pandas as pd
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.ml.explainer import shap_explainer
from app.ml.model_registry import model_registry
from app.ml.predictor import (
    cargar_registros_completos_df,
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
)
from app.schemas.api_schemas import ExplainResponseOut, ExplicacionOut

router = APIRouter(tags=["Explicabilidad TreeSHAP"])


@router.get(
    "/explain/daily/{fecha}",
    response_model=ExplainResponseOut,
    summary="Explicabilidad local TreeSHAP en escala diaria (espacio log-margin)",
)
def explain_daily(
    fecha: date,
    top_n: int = Query(
        default=15,
        ge=1,
        le=109,
        description="Número de factores principales ordenados por |SHAP|.",
    ),
    db: Session = Depends(get_db),
) -> ExplainResponseOut:
    assert model_registry.contrato_diario is not None
    if fecha.year == 2020:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "El año 2020 está excluido del modelado predictivo y de rezagos por "
                "anomalía COVID-19 (solo se conserva en el histórico para auditoría visual)."
            ),
        )

    df_raw = cargar_registros_completos_df(db)
    if df_raw.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen registros diarios cargados en la base de datos.",
        )

    raw_fechas = set(pd.to_datetime(df_raw["fecha"]).dt.date)
    if fecha not in raw_fechas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La fecha {fecha.isoformat()} no cuenta con datos registrados en la base de datos.",
        )

    serie_d = generar_serie_predicciones_diarias(df_raw, registry=model_registry)
    fechas_d = pd.to_datetime(serie_d["fecha"]).dt.date
    match = serie_d[fechas_d == fecha]
    if match.empty:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"La fecha {fecha.isoformat()} se encuentra dentro de la ventana inicial de "
                "30 días de calentamiento de rezagos y no genera vector completo de 109 variables."
            ),
        )

    row_df = match.iloc[[-1]]
    row = row_df.iloc[0]
    pred_val = float(row["prediccion"])
    X_row = row_df.loc[:, list(model_registry.contrato_diario.features)]
    shap_dict = shap_explainer.explicar(
        X_row=X_row,
        escala="DIARIA",
        prediccion=pred_val,
        top_n=top_n,
        registry=model_registry,
    )
    asma_val = row["Asma"]

    return ExplainResponseOut(
        escala="DIARIA",
        fecha_objetivo=fecha,
        modelo="LightGBM Poisson (Doble Escala)",
        asma_real=int(asma_val) if pd.notna(asma_val) else None,
        prediccion=round(pred_val, 4),
        alerta_activa=bool(row["alerta_activa"]),
        nivel_riesgo=str(row["nivel_riesgo"]),  # type: ignore[arg-type]
        corte_calibrado_f1=model_registry.contrato_diario.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_diario.umbral_alerta_p75,
        modo_inercia=str(row["modo_inercia"]),  # type: ignore[arg-type]
        dias_sin_dato_oficial=int(row["dias_sin_dato_oficial"]),
        explicacion=ExplicacionOut(**shap_dict),
    )


@router.get(
    "/explain/weekly/{fecha_domingo}",
    response_model=ExplainResponseOut,
    summary="Explicabilidad local TreeSHAP en Semana Epidemiológica W-SUN",
)
def explain_weekly(
    fecha_domingo: date,
    top_n: int = Query(
        default=15,
        ge=1,
        le=48,
        description="Número de factores principales ordenados por |SHAP|.",
    ),
    db: Session = Depends(get_db),
) -> ExplainResponseOut:
    assert model_registry.contrato_semanal is not None
    if fecha_domingo.weekday() != 6:
        domingo_sugerido = fecha_domingo + timedelta(days=(6 - fecha_domingo.weekday()) % 7)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"La fecha {fecha_domingo.isoformat()} no corresponde a un domingo de cierre "
                f"W-SUN. Pruebe con el domingo de su semana epidemiológica: {domingo_sugerido.isoformat()}."
            ),
        )
    if fecha_domingo.year == 2020:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El año 2020 está excluido del modelado semanal W-SUN por anomalía COVID-19.",
        )

    df_raw = cargar_registros_completos_df(db)
    serie_w = generar_serie_predicciones_semanales(df_raw, registry=model_registry)
    if serie_w.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen semanas epidemiológicas disponibles para explicar.",
        )

    fechas_w = pd.to_datetime(serie_w["fecha"]).dt.date
    match = serie_w[fechas_w == fecha_domingo]
    if match.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"No hay predicción semanal completa (7 días de clima y 4 semanas de rezago) "
                f"para el domingo {fecha_domingo.isoformat()}."
            ),
        )

    row_df = match.iloc[[-1]]
    row = row_df.iloc[0]
    pred_val = float(row["prediccion"])
    X_row = row_df.loc[:, list(model_registry.contrato_semanal.features)]
    shap_dict = shap_explainer.explicar(
        X_row=X_row,
        escala="SEMANAL",
        prediccion=pred_val,
        top_n=top_n,
        registry=model_registry,
    )
    asma_val = row["Asma"]

    return ExplainResponseOut(
        escala="SEMANAL",
        fecha_objetivo=fecha_domingo,
        modelo="LightGBM Poisson (Doble Escala)",
        asma_real=int(asma_val) if pd.notna(asma_val) else None,
        prediccion=round(pred_val, 4),
        alerta_activa=bool(row["alerta_activa"]),
        nivel_riesgo=str(row["nivel_riesgo"]),  # type: ignore[arg-type]
        corte_calibrado_f1=model_registry.contrato_semanal.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_semanal.umbral_alerta_p75,
        modo_inercia=str(row["modo_inercia"]),  # type: ignore[arg-type]
        dias_sin_dato_oficial=int(row["dias_sin_dato_oficial"]),
        explicacion=ExplicacionOut(**shap_dict),
    )
