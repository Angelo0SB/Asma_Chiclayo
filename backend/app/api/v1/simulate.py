from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.helpers import lima_today
from app.db.session import get_db
from app.ml.explainer import shap_explainer
from app.ml.model_registry import model_registry
from app.ml.predictor import cargar_registros_completos_df, simular_escenario
from app.schemas.api_schemas import SimulateRequestIn, SimulateResponseOut

router = APIRouter(tags=["Simulador de Escenarios"])


@router.post(
    "/simulate",
    response_model=SimulateResponseOut,
    summary="Simulador '¿Qué pasaría si...?' en memoria sin alterar MariaDB",
)
def simulate_scenario(
    payload: SimulateRequestIn,
    db: Session = Depends(get_db),
) -> SimulateResponseOut:
    df_raw = cargar_registros_completos_df(db)
    if df_raw.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existen datos cargados para ejecutar la simulación.",
        )

    fecha_objetivo = payload.fecha_base
    if fecha_objetivo is None and payload.escala == "DIARIA":
        # Preferir hoy en Lima si existe en la BD; si no, simular_escenario toma la última disponible
        import pandas as pd

        hoy = lima_today()
        fechas_disponibles = set(pd.to_datetime(df_raw["fecha"]).dt.date)
        if hoy in fechas_disponibles:
            fecha_objetivo = hoy

    try:
        resultado = simular_escenario(
            df_raw=df_raw,
            escala=payload.escala,
            fecha_base=fecha_objetivo,
            ventana_exposicion_dias=payload.ventana_exposicion_dias,
            pm25_mean=payload.pm25_mean,
            pm25_max=payload.pm25_max,
            pm25_min=payload.pm25_min,
            so2_mean=payload.so2_mean,
            so2_max=payload.so2_max,
            so2_min=payload.so2_min,
            temp_mean=payload.temp_mean,
            temp_max=payload.temp_max,
            temp_min=payload.temp_min,
            dtr=payload.dtr,
            humedad_mean=payload.humedad_mean,
            humedad_relativa_pct=payload.humedad_relativa_pct,
            presion_hpa=payload.presion_hpa,
            top_n=payload.top_n,
            registry=model_registry,
            explainer=shap_explainer,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    resultado["modelo"] = "LightGBM Poisson (Doble Escala)"
    return SimulateResponseOut(**resultado)
