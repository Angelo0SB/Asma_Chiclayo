from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

from app.core.config import get_settings
from app.ml.model_registry import model_registry
from app.schemas.api_schemas import (
    DailyPredictionItemOut,
    WeeklyPredictionItemOut,
)


def lima_today() -> date:
    settings = get_settings()
    return datetime.now(ZoneInfo(settings.TZ)).date()


def row_to_daily_item(row: pd.Series) -> DailyPredictionItemOut:
    assert model_registry.contrato_diario is not None
    asma_val = row["Asma"]
    asma_real = int(asma_val) if pd.notna(asma_val) else None
    return DailyPredictionItemOut(
        fecha=pd.Timestamp(row["fecha"]).date(),
        prediccion=round(float(row["prediccion"]), 4),
        asma_real=asma_real,
        alerta_activa=bool(row["alerta_activa"]),
        nivel_riesgo=str(row["nivel_riesgo"]),  # type: ignore[arg-type]
        corte_calibrado_f1=model_registry.contrato_diario.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_diario.umbral_alerta_p75,
        modo_inercia=str(row["modo_inercia"]),  # type: ignore[arg-type]
        dias_sin_dato_oficial=int(row["dias_sin_dato_oficial"]),
        fuente_asma=str(row["fuente_asma"]),
        fuente_clima=str(row["fuente_clima"]),
        pm25_mean=round(float(row["PM2.5_mean"]), 4),
        so2_mean=round(float(row["SO2_mean"]), 4),
        temp_mean=round(float(row["Temp_mean"]), 4),
        dtr=round(float(row["DTR"]), 4),
        humedad_mean=round(float(row["Humedad_mean"]), 4),
    )


def row_to_weekly_item(row: pd.Series) -> WeeklyPredictionItemOut:
    assert model_registry.contrato_semanal is not None
    fecha_dom = pd.Timestamp(row["fecha"]).date()
    iso_cal = fecha_dom.isocalendar()
    asma_val = row["Asma"]
    asma_real = int(asma_val) if pd.notna(asma_val) else None
    return WeeklyPredictionItemOut(
        fecha_domingo=fecha_dom,
        semana_iso=int(iso_cal.week),
        anio_iso=int(iso_cal.year),
        prediccion=round(float(row["prediccion"]), 4),
        asma_real_semanal=asma_real,
        asma_dias_observados=int(row["asma_dias_observados"]),
        alerta_activa=bool(row["alerta_activa"]),
        nivel_riesgo=str(row["nivel_riesgo"]),  # type: ignore[arg-type]
        corte_calibrado_f1=model_registry.contrato_semanal.corte_calibrado_f1,
        umbral_alerta_p75=model_registry.contrato_semanal.umbral_alerta_p75,
        modo_inercia=str(row["modo_inercia"]),  # type: ignore[arg-type]
        dias_sin_dato_oficial=int(row["dias_sin_dato_oficial"]),
        pm25_mean=round(float(row["PM2.5_mean"]), 4),
        pm25_max=round(float(row["PM2.5_max"]), 4),
        so2_mean=round(float(row["SO2_mean"]), 4),
        temp_mean=round(float(row["Temp_mean"]), 4),
        dtr=round(float(row["DTR"]), 4),
        humedad_mean=round(float(row["Humedad_mean"]), 4),
    )
