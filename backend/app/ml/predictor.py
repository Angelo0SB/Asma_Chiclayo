from datetime import date, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    DailyRecord,
    EscalaPrediccion,
    ModoInercia,
    NivelRiesgo,
    PredictionLog,
)
from app.ml.explainer import TreeShapExplainer, shap_explainer
from app.ml.feature_engineering import (
    DAILY_FEATURE_COLUMNS,
    WEEKLY_FEATURE_COLUMNS,
    calcular_humedad_especifica_gkg,
)
from app.ml.model_registry import ModelRegistry, model_registry

OFFICIAL_ASMA_SOURCES: frozenset[str] = frozenset({"SEED_TESIS", "MINSA_OFICIAL"})

ENV_DAILY_COLS: tuple[str, ...] = (
    "PM2.5_mean",
    "PM2.5_max",
    "SO2_mean",
    "SO2_max",
    "Temp_mean",
    "Temp_min",
    "DTR",
    "Humedad_mean",
)

ENV_WEEKLY_COLS: tuple[str, ...] = (
    "PM2.5_mean",
    "PM2.5_max",
    "SO2_mean",
    "Temp_mean",
    "DTR",
    "Humedad_mean",
)


def cargar_registros_completos_df(db: Session) -> pd.DataFrame:
    """
    Carga daily_records ordenado cronológicamente conservando las 15 columnas ML
    más fuente_asma y fuente_clima para trazabilidad e inercia recursiva.
    """
    records = db.scalars(
        select(DailyRecord).order_by(DailyRecord.fecha.asc())
    ).all()
    rows = [
        {
            "fecha": rec.fecha,
            "Asma": rec.asma,
            "PM2.5_mean": rec.pm25_mean,
            "PM2.5_max": rec.pm25_max,
            "PM2.5_min": rec.pm25_min,
            "SO2_mean": rec.so2_mean,
            "SO2_max": rec.so2_max,
            "SO2_min": rec.so2_min,
            "Temp_mean": rec.temp_mean,
            "Temp_max": rec.temp_max,
            "Temp_min": rec.temp_min,
            "DTR": rec.dtr,
            "Humedad_mean": rec.humedad_mean,
            "Humedad_max": rec.humedad_max,
            "Humedad_min": rec.humedad_min,
            "fuente_asma": rec.fuente_asma.value,
            "fuente_clima": rec.fuente_clima.value,
        }
        for rec in records
    ]
    return pd.DataFrame(rows)


def obtener_ultima_fecha_oficial(df_raw: pd.DataFrame) -> date | None:
    """Devuelve la fecha más reciente con conteo oficial de asma (SEED_TESIS o MINSA_OFICIAL)."""
    if df_raw.empty:
        return None
    fechas = pd.to_datetime(df_raw["fecha"]).dt.date
    asma_obs = df_raw["Asma"].notna()
    if "fuente_asma" in df_raw.columns:
        oficial_mask = asma_obs & df_raw["fuente_asma"].isin(OFFICIAL_ASMA_SOURCES)
        if oficial_mask.any():
            return max(fechas[oficial_mask])
    if asma_obs.any():
        return max(fechas[asma_obs])
    return None


def _preparar_base_temporal(df_raw: pd.DataFrame) -> pd.DataFrame:
    d = df_raw.copy()
    if d.empty:
        return d
    d["fecha"] = pd.to_datetime(d["fecha"])
    if "fuente_asma" not in d.columns:
        d["fuente_asma"] = np.where(d["Asma"].notna(), "SEED_TESIS", "PENDIENTE")
    if "fuente_clima" not in d.columns:
        d["fuente_clima"] = "MERRA2_SEED"
    return d.sort_values("fecha").reset_index(drop=True)


def _separar_bloques(d: pd.DataFrame) -> list[pd.DataFrame]:
    bloques: list[pd.DataFrame] = []
    pre = d[d["fecha"].dt.year <= 2019]
    if not pre.empty:
        bloques.append(pre.reset_index(drop=True))
    post = d[d["fecha"].dt.year >= 2021]
    if not post.empty:
        bloques.append(post.reset_index(drop=True))
    return bloques


def _predecir_bloque_diario(
    bloque: pd.DataFrame,
    reg: ModelRegistry,
    ultima_fecha_oficial: date | None,
) -> pd.DataFrame:
    contrato = reg.contrato_diario
    modelo = reg.modelo_diario
    assert contrato is not None and modelo is not None

    d = bloque.copy().sort_values("fecha").reset_index(drop=True)
    n = len(d)
    if n <= 30:
        return pd.DataFrame()

    # 1. Variables ambientales (vectorizadas) y calendario
    for col in ENV_DAILY_COLS:
        for l in [1, 2, 3, 5, 7]:
            d[f"{col}_lag{l}"] = d[col].shift(l)
        d[f"{col}_roll3"] = d[col].shift(1).rolling(3).mean()
        d[f"{col}_roll7"] = d[col].shift(1).rolling(7).mean()
        d[f"{col}_roll15"] = d[col].shift(1).rolling(15).mean()
        d[f"{col}_roll30"] = d[col].shift(1).rolling(30).mean()

    d["dia_semana"] = d["fecha"].dt.dayofweek
    d["mes"] = d["fecha"].dt.month
    d["dia_anio"] = d["fecha"].dt.dayofyear
    d["es_lunes"] = (d["dia_semana"] == 0).astype(int)
    d["es_finde"] = (d["dia_semana"] >= 5).astype(int)
    d["dia_sem_sin"] = np.sin(2 * np.pi * d["dia_semana"] / 7.0)
    d["dia_sem_cos"] = np.cos(2 * np.pi * d["dia_semana"] / 7.0)
    d["mes_sin"] = np.sin(2 * np.pi * d["mes"] / 12.0)
    d["mes_cos"] = np.cos(2 * np.pi * d["mes"] / 12.0)

    # 2. Preparación de matriz numérica en el orden exacto de las 109 features
    feat_names = list(contrato.features)
    feat_idx = {name: idx for idx, name in enumerate(feat_names)}

    for col_asma in (
        "Asma_lag1",
        "Asma_lag2",
        "Asma_lag3",
        "Asma_lag4",
        "Asma_lag5",
        "Asma_lag6",
        "Asma_lag7",
        "Asma_roll3",
        "Asma_roll7",
        "Asma_roll14",
        "Asma_roll30",
        "Asma_ewm7",
        "Asma_ewm14",
        "Asma_std7",
        "Asma_same_dow_4w",
    ):
        d[col_asma] = np.nan

    X_mat = d.loc[:, feat_names].to_numpy(dtype=float, copy=True)

    asma_series = pd.to_numeric(d["Asma"], errors="coerce")
    asma_obs_mask = asma_series.notna().to_numpy(dtype=bool)
    asma_eff = asma_series.to_numpy(dtype=float, copy=True)

    alpha7 = 2.0 / 8.0
    alpha14 = 2.0 / 15.0
    ewm7 = np.full(n, np.nan, dtype=float)
    ewm14 = np.full(n, np.nan, dtype=float)

    # Identificar si existe un prefijo completamente observado para inferencia en lote
    missing_indices = np.flatnonzero(~asma_obs_mask)
    first_missing = int(missing_indices[0]) if len(missing_indices) > 0 else n

    preds = np.full(n, np.nan, dtype=float)
    booster = modelo.booster_

    # Tramo observado continuo (hasta first_missing - 1)
    if first_missing > 1:
        ewm7[1] = asma_eff[0]
        ewm14[1] = asma_eff[0]
        for i in range(2, min(first_missing + 1, n)):
            ewm7[i] = alpha7 * asma_eff[i - 1] + (1.0 - alpha7) * ewm7[i - 1]
            ewm14[i] = alpha14 * asma_eff[i - 1] + (1.0 - alpha14) * ewm14[i - 1]

    idx_l1 = feat_idx["Asma_lag1"]
    idx_l2 = feat_idx["Asma_lag2"]
    idx_l3 = feat_idx["Asma_lag3"]
    idx_l4 = feat_idx["Asma_lag4"]
    idx_l5 = feat_idx["Asma_lag5"]
    idx_l6 = feat_idx["Asma_lag6"]
    idx_l7 = feat_idx["Asma_lag7"]
    idx_r3 = feat_idx["Asma_roll3"]
    idx_r7 = feat_idx["Asma_roll7"]
    idx_r14 = feat_idx["Asma_roll14"]
    idx_r30 = feat_idx["Asma_roll30"]
    idx_e7 = feat_idx["Asma_ewm7"]
    idx_e14 = feat_idx["Asma_ewm14"]
    idx_s7 = feat_idx["Asma_std7"]
    idx_dow = feat_idx["Asma_same_dow_4w"]

    def _fill_asma_row(row_i: int) -> None:
        X_mat[row_i, idx_l1] = asma_eff[row_i - 1]
        X_mat[row_i, idx_l2] = asma_eff[row_i - 2]
        X_mat[row_i, idx_l3] = asma_eff[row_i - 3]
        X_mat[row_i, idx_l4] = asma_eff[row_i - 4]
        X_mat[row_i, idx_l5] = asma_eff[row_i - 5]
        X_mat[row_i, idx_l6] = asma_eff[row_i - 6]
        X_mat[row_i, idx_l7] = asma_eff[row_i - 7]
        X_mat[row_i, idx_r3] = float(np.mean(asma_eff[row_i - 3 : row_i]))
        X_mat[row_i, idx_r7] = float(np.mean(asma_eff[row_i - 7 : row_i]))
        X_mat[row_i, idx_r14] = float(np.mean(asma_eff[row_i - 14 : row_i]))
        X_mat[row_i, idx_r30] = float(np.mean(asma_eff[row_i - 30 : row_i]))
        X_mat[row_i, idx_e7] = ewm7[row_i]
        X_mat[row_i, idx_e14] = ewm14[row_i]
        X_mat[row_i, idx_s7] = float(np.std(asma_eff[row_i - 7 : row_i], ddof=1))
        X_mat[row_i, idx_dow] = (
            asma_eff[row_i - 7]
            + asma_eff[row_i - 14]
            + asma_eff[row_i - 21]
            + asma_eff[row_i - 28]
        ) / 4.0

    batch_end = min(first_missing + 1, n)
    if batch_end > 30:
        for i in range(30, batch_end):
            _fill_asma_row(i)
        batch_preds = np.clip(booster.predict(X_mat[30:batch_end]), 0.0, None)
        preds[30:batch_end] = batch_preds
        for i in range(30, batch_end):
            if not asma_obs_mask[i]:
                asma_eff[i] = float(preds[i])

    # Tramo autoregresivo (si existen valores nulos de asma)
    start_rec = max(30, batch_end)
    for i in range(start_rec, n):
        if i == 1:
            ewm7[i] = asma_eff[0]
            ewm14[i] = asma_eff[0]
        else:
            ewm7[i] = alpha7 * asma_eff[i - 1] + (1.0 - alpha7) * ewm7[i - 1]
            ewm14[i] = alpha14 * asma_eff[i - 1] + (1.0 - alpha14) * ewm14[i - 1]

        _fill_asma_row(i)
        y_hat = float(max(0.0, float(booster.predict(X_mat[i : i + 1])[0])))
        preds[i] = y_hat
        if not asma_obs_mask[i]:
            asma_eff[i] = y_hat

    # 3. Ensamblado de salidas válidas (i >= 30)
    valid_df = pd.DataFrame(X_mat[30:], columns=feat_names)
    fechas_valid = d["fecha"].iloc[30:].reset_index(drop=True)
    asma_real_valid = d["Asma"].iloc[30:].reset_index(drop=True)
    fuente_asma_valid = d["fuente_asma"].iloc[30:].reset_index(drop=True)
    fuente_clima_valid = d["fuente_clima"].iloc[30:].reset_index(drop=True)

    modos: list[str] = []
    dias_brecha: list[int] = []
    alertas: list[bool] = []
    niveles: list[str] = []
    preds_valid = preds[30:]

    for offset, i in enumerate(range(30, n)):
        missing_lags = int((~asma_obs_mask[i - 30 : i]).sum())
        if missing_lags == 0:
            modo = ModoInercia.REAL.value
        elif missing_lags == 30:
            modo = ModoInercia.RECURSIVO.value
        else:
            modo = ModoInercia.MIXTO.value
        modos.append(modo)

        fecha_dt = fechas_valid.iloc[offset].date()
        fuente_a = str(fuente_asma_valid.iloc[offset])
        if asma_obs_mask[i] and (
            fuente_a in OFFICIAL_ASMA_SOURCES
            or (ultima_fecha_oficial is not None and fecha_dt <= ultima_fecha_oficial)
        ):
            brecha = 0
        elif ultima_fecha_oficial is not None:
            brecha = max(0, (fecha_dt - ultima_fecha_oficial).days)
        else:
            brecha = 0
        dias_brecha.append(brecha)

        evaluacion = reg.evaluar_alerta(float(preds_valid[offset]), "DIARIA")
        alertas.append(bool(evaluacion["alerta_activa"]))
        niveles.append(str(evaluacion["nivel_riesgo"]))

    valid_df.insert(0, "fecha", fechas_valid)
    valid_df.insert(1, "Asma", asma_real_valid)
    valid_df["prediccion"] = np.round(preds_valid, 4)
    valid_df["alerta_activa"] = alertas
    valid_df["nivel_riesgo"] = niveles
    valid_df["modo_inercia"] = modos
    valid_df["dias_sin_dato_oficial"] = dias_brecha
    valid_df["fuente_asma"] = fuente_asma_valid
    valid_df["fuente_clima"] = fuente_clima_valid
    return valid_df


def generar_serie_predicciones_diarias(
    df_raw: pd.DataFrame,
    registry: ModelRegistry | None = None,
) -> pd.DataFrame:
    """
    Genera la serie diaria completa con las 109 variables exactas, predicción,
    semáforo de alerta y trazabilidad de inercia REAL/MIXTO/RECURSIVO.
    """
    reg = registry or model_registry
    if not reg.is_loaded:
        raise RuntimeError("El registro de modelos LightGBM Poisson no está cargado.")

    d = _preparar_base_temporal(df_raw)
    if d.empty:
        return pd.DataFrame()

    ultima_oficial = obtener_ultima_fecha_oficial(d)
    bloques_out = [
        _predecir_bloque_diario(bloque, reg=reg, ultima_fecha_oficial=ultima_oficial)
        for bloque in _separar_bloques(d)
    ]
    bloques_out = [b for b in bloques_out if not b.empty]
    if not bloques_out:
        return pd.DataFrame()
    return pd.concat(bloques_out, ignore_index=True)


def _predecir_bloque_semanal(
    bloque: pd.DataFrame,
    reg: ModelRegistry,
    ultima_fecha_oficial: date | None,
) -> pd.DataFrame:
    contrato = reg.contrato_semanal
    modelo = reg.modelo_semanal
    assert contrato is not None and modelo is not None

    b = bloque.copy().sort_values("fecha").reset_index(drop=True)
    resampled = b.set_index("fecha").resample("W-SUN")
    w = resampled.agg(
        {
            "PM2.5_mean": ["count", "mean"],
            "PM2.5_max": "max",
            "SO2_mean": "mean",
            "SO2_max": "max",
            "Temp_mean": "mean",
            "Temp_min": "min",
            "DTR": "mean",
            "Humedad_mean": "mean",
            "Asma": "count",
        }
    )
    w.columns = [
        "dias_en_sem",
        "PM2.5_mean",
        "PM2.5_max",
        "SO2_mean",
        "SO2_max",
        "Temp_mean",
        "Temp_min",
        "DTR",
        "Humedad_mean",
        "asma_dias_obs",
    ]
    w["Asma"] = resampled["Asma"].sum(min_count=7)
    w = w.reset_index()
    w = w[w["dias_en_sem"] == 7].drop(columns=["dias_en_sem"]).reset_index(drop=True)

    n = len(w)
    if n <= 4:
        return pd.DataFrame()

    for col in ENV_WEEKLY_COLS:
        for l in [1, 2, 3, 4]:
            w[f"{col}_lag{l}"] = w[col].shift(l)
        w[f"{col}_roll4"] = w[col].shift(1).rolling(4).mean()

    w["mes"] = w["fecha"].dt.month
    w["sem_anio"] = w["fecha"].dt.isocalendar().week.astype(int)
    w["sem_sin"] = np.sin(2 * np.pi * w["sem_anio"] / 52.0)
    w["sem_cos"] = np.cos(2 * np.pi * w["sem_anio"] / 52.0)

    feat_names = list(contrato.features)
    feat_idx = {name: idx for idx, name in enumerate(feat_names)}
    for col_asma in (
        "Asma_lag1",
        "Asma_lag2",
        "Asma_lag3",
        "Asma_lag4",
        "Asma_roll4",
        "Asma_ewm4",
    ):
        w[col_asma] = np.nan

    X_mat = w.loc[:, feat_names].to_numpy(dtype=float, copy=True)

    asma_series = pd.to_numeric(w["Asma"], errors="coerce")
    week_obs_mask = (w["asma_dias_obs"] == 7).to_numpy(dtype=bool) & asma_series.notna().to_numpy(
        dtype=bool
    )
    asma_eff = asma_series.to_numpy(dtype=float, copy=True)

    alpha4 = 2.0 / 5.0
    ewm4 = np.full(n, np.nan, dtype=float)
    preds = np.full(n, np.nan, dtype=float)
    booster = modelo.booster_

    missing_indices = np.flatnonzero(~week_obs_mask)
    first_missing = int(missing_indices[0]) if len(missing_indices) > 0 else n

    if first_missing > 1:
        ewm4[1] = asma_eff[0]
        for i in range(2, min(first_missing + 1, n)):
            ewm4[i] = alpha4 * asma_eff[i - 1] + (1.0 - alpha4) * ewm4[i - 1]

    idx_l1 = feat_idx["Asma_lag1"]
    idx_l2 = feat_idx["Asma_lag2"]
    idx_l3 = feat_idx["Asma_lag3"]
    idx_l4 = feat_idx["Asma_lag4"]
    idx_r4 = feat_idx["Asma_roll4"]
    idx_e4 = feat_idx["Asma_ewm4"]

    def _fill_asma_week(row_i: int) -> None:
        X_mat[row_i, idx_l1] = asma_eff[row_i - 1]
        X_mat[row_i, idx_l2] = asma_eff[row_i - 2]
        X_mat[row_i, idx_l3] = asma_eff[row_i - 3]
        X_mat[row_i, idx_l4] = asma_eff[row_i - 4]
        X_mat[row_i, idx_r4] = float(np.mean(asma_eff[row_i - 4 : row_i]))
        X_mat[row_i, idx_e4] = ewm4[row_i]

    batch_end = min(first_missing + 1, n)
    if batch_end > 4:
        for i in range(4, batch_end):
            _fill_asma_week(i)
        batch_preds = np.clip(booster.predict(X_mat[4:batch_end]), 0.0, None)
        preds[4:batch_end] = batch_preds
        for i in range(4, batch_end):
            if not week_obs_mask[i]:
                asma_eff[i] = float(preds[i])

    start_rec = max(4, batch_end)
    for i in range(start_rec, n):
        if i == 1:
            ewm4[i] = asma_eff[0]
        else:
            ewm4[i] = alpha4 * asma_eff[i - 1] + (1.0 - alpha4) * ewm4[i - 1]
        _fill_asma_week(i)
        y_hat = float(max(0.0, float(booster.predict(X_mat[i : i + 1])[0])))
        preds[i] = y_hat
        if not week_obs_mask[i]:
            asma_eff[i] = y_hat

    valid_df = pd.DataFrame(X_mat[4:], columns=feat_names)
    fechas_valid = w["fecha"].iloc[4:].reset_index(drop=True)
    asma_real_valid = [
        int(round(val)) if bool(week_obs_mask[i]) else None
        for i, val in zip(range(4, n), w["Asma"].iloc[4:], strict=True)
    ]
    asma_dias_obs_valid = w["asma_dias_obs"].iloc[4:].astype(int).reset_index(drop=True)

    modos: list[str] = []
    dias_brecha: list[int] = []
    alertas: list[bool] = []
    niveles: list[str] = []
    preds_valid = preds[4:]

    for offset, i in enumerate(range(4, n)):
        missing_lags = int((~week_obs_mask[i - 4 : i]).sum())
        if missing_lags == 0:
            modo = ModoInercia.REAL.value
        elif missing_lags == 4:
            modo = ModoInercia.RECURSIVO.value
        else:
            modo = ModoInercia.MIXTO.value
        modos.append(modo)

        fecha_dt = fechas_valid.iloc[offset].date()
        if week_obs_mask[i]:
            brecha = 0
        elif ultima_fecha_oficial is not None:
            brecha = max(0, (fecha_dt - ultima_fecha_oficial).days)
        else:
            brecha = 0
        dias_brecha.append(brecha)

        evaluacion = reg.evaluar_alerta(float(preds_valid[offset]), "SEMANAL")
        alertas.append(bool(evaluacion["alerta_activa"]))
        niveles.append(str(evaluacion["nivel_riesgo"]))

    valid_df.insert(0, "fecha", fechas_valid)
    valid_df.insert(1, "Asma", asma_real_valid)
    valid_df["asma_dias_observados"] = asma_dias_obs_valid
    valid_df["prediccion"] = np.round(preds_valid, 4)
    valid_df["alerta_activa"] = alertas
    valid_df["nivel_riesgo"] = niveles
    valid_df["modo_inercia"] = modos
    valid_df["dias_sin_dato_oficial"] = dias_brecha
    return valid_df


def generar_serie_predicciones_semanales(
    df_raw: pd.DataFrame,
    registry: ModelRegistry | None = None,
) -> pd.DataFrame:
    """
    Genera la serie semanal W-SUN (semanas completas de 7 días de clima) con las
    48 variables exactas, predicción, semáforo y trazabilidad de inercia.
    """
    reg = registry or model_registry
    if not reg.is_loaded:
        raise RuntimeError("El registro de modelos LightGBM Poisson no está cargado.")

    d = _preparar_base_temporal(df_raw)
    if d.empty:
        return pd.DataFrame()

    ultima_oficial = obtener_ultima_fecha_oficial(d)
    bloques_out = [
        _predecir_bloque_semanal(bloque, reg=reg, ultima_fecha_oficial=ultima_oficial)
        for bloque in _separar_bloques(d)
    ]
    bloques_out = [b for b in bloques_out if not b.empty]
    if not bloques_out:
        return pd.DataFrame()
    return pd.concat(bloques_out, ignore_index=True)


def simular_escenario(
    df_raw: pd.DataFrame,
    escala: Literal["DIARIA", "SEMANAL"] = "DIARIA",
    fecha_base: date | None = None,
    ventana_exposicion_dias: int = 7,
    pm25_mean: float | None = None,
    pm25_max: float | None = None,
    pm25_min: float | None = None,
    so2_mean: float | None = None,
    so2_max: float | None = None,
    so2_min: float | None = None,
    temp_mean: float | None = None,
    temp_max: float | None = None,
    temp_min: float | None = None,
    dtr: float | None = None,
    humedad_mean: float | None = None,
    humedad_relativa_pct: float | None = None,
    presion_hpa: float = 1013.25,
    top_n: int = 10,
    registry: ModelRegistry | None = None,
    explainer: TreeShapExplainer | None = None,
) -> dict[str, Any]:
    """
    Ejecuta una simulación '¿Qué pasaría si...?' en memoria sin modificar MariaDB,
    comparando predicción base vs. simulada y su desglose TreeSHAP.
    """
    reg = registry or model_registry
    exp = explainer or shap_explainer

    if escala == "DIARIA":
        serie_base = generar_serie_predicciones_diarias(df_raw, registry=reg)
        contrato = reg.contrato_diario
    else:
        serie_base = generar_serie_predicciones_semanales(df_raw, registry=reg)
        contrato = reg.contrato_semanal

    if serie_base.empty or contrato is None:
        raise ValueError("No existen registros suficientes para ejecutar la simulación.")

    fechas_serie = pd.to_datetime(serie_base["fecha"]).dt.date
    if fecha_base is None:
        fecha_obj = fechas_serie.iloc[-1]
    else:
        fecha_obj = fecha_base

    if fecha_obj not in set(fechas_serie):
        raise ValueError(
            f"La fecha objetivo {fecha_obj.isoformat()} no tiene cobertura válida para escala {escala}."
        )

    row_base = serie_base.loc[fechas_serie == fecha_obj].iloc[[-1]].copy()
    pred_base = float(row_base["prediccion"].iloc[0])
    eval_base = reg.evaluar_alerta(pred_base, escala)
    shap_base = exp.explicar(
        X_row=row_base.loc[:, list(contrato.features)],
        escala=escala,
        prediccion=pred_base,
        top_n=top_n,
        registry=reg,
    )

    # Copia profunda en memoria para aplicar la perturbación ambiental
    df_sim = df_raw.copy(deep=True)
    df_sim["_fecha_dt"] = pd.to_datetime(df_sim["fecha"]).dt.date
    ventana_inicio = fecha_obj - timedelta(days=max(1, ventana_exposicion_dias) - 1)
    mask_win = (df_sim["_fecha_dt"] >= ventana_inicio) & (
        df_sim["_fecha_dt"] <= fecha_obj
    )

    if not mask_win.any():
        raise ValueError(
            f"No se encontraron días dentro de la ventana de simulación ({ventana_inicio} a {fecha_obj})."
        )

    # 1. Ajuste de contaminantes (PM2.5 y SO2)
    def _ajustar_contaminante(
        col_mean: str,
        col_max: str,
        col_min: str,
        val_mean: float | None,
        val_max: float | None,
        val_min: float | None,
    ) -> None:
        if val_mean is not None:
            orig_mean = df_sim.loc[mask_win, col_mean].to_numpy(dtype=float)
            safe_mean = np.where(orig_mean > 1e-6, orig_mean, 1.0)
            ratio = val_mean / safe_mean
            df_sim.loc[mask_win, col_mean] = float(val_mean)
            if val_max is None:
                df_sim.loc[mask_win, col_max] = np.maximum(
                    float(val_mean),
                    df_sim.loc[mask_win, col_max].to_numpy(dtype=float) * ratio,
                )
            if val_min is None:
                df_sim.loc[mask_win, col_min] = np.minimum(
                    float(val_mean),
                    df_sim.loc[mask_win, col_min].to_numpy(dtype=float) * ratio,
                )
        if val_max is not None:
            df_sim.loc[mask_win, col_max] = float(val_max)
        if val_min is not None:
            df_sim.loc[mask_win, col_min] = float(val_min)

    _ajustar_contaminante(
        "PM2.5_mean", "PM2.5_max", "PM2.5_min", pm25_mean, pm25_max, pm25_min
    )
    _ajustar_contaminante(
        "SO2_mean", "SO2_max", "SO2_min", so2_mean, so2_max, so2_min
    )

    # 2. Ajuste térmico coherente (Temp_mean, Temp_max, Temp_min, DTR)
    if temp_max is not None or temp_min is not None:
        if temp_mean is not None:
            df_sim.loc[mask_win, "Temp_mean"] = float(temp_mean)
        if temp_max is not None:
            df_sim.loc[mask_win, "Temp_max"] = float(temp_max)
        if temp_min is not None:
            df_sim.loc[mask_win, "Temp_min"] = float(temp_min)
        if dtr is not None:
            df_sim.loc[mask_win, "DTR"] = float(dtr)
        else:
            df_sim.loc[mask_win, "DTR"] = (
                df_sim.loc[mask_win, "Temp_max"] - df_sim.loc[mask_win, "Temp_min"]
            ).clip(lower=0.0)
    elif temp_mean is not None or dtr is not None:
        eff_tmean = (
            np.full(int(mask_win.sum()), float(temp_mean))
            if temp_mean is not None
            else df_sim.loc[mask_win, "Temp_mean"].to_numpy(dtype=float)
        )
        eff_dtr = (
            np.full(int(mask_win.sum()), float(dtr))
            if dtr is not None
            else df_sim.loc[mask_win, "DTR"].to_numpy(dtype=float)
        )
        df_sim.loc[mask_win, "Temp_mean"] = eff_tmean
        df_sim.loc[mask_win, "DTR"] = eff_dtr
        df_sim.loc[mask_win, "Temp_min"] = eff_tmean - (eff_dtr / 2.0)
        df_sim.loc[mask_win, "Temp_max"] = eff_tmean + (eff_dtr / 2.0)

    # 3. Ajuste de humedad específica (g/kg directo o conversión psicrométrica desde HR %)
    humedad_objetivo_gkg: float | None = None
    if humedad_mean is not None:
        humedad_objetivo_gkg = float(humedad_mean)
        orig_hum = df_sim.loc[mask_win, "Humedad_mean"].to_numpy(dtype=float)
        delta_h = humedad_objetivo_gkg - orig_hum
        df_sim.loc[mask_win, "Humedad_mean"] = humedad_objetivo_gkg
        df_sim.loc[mask_win, "Humedad_max"] = np.maximum(
            humedad_objetivo_gkg,
            df_sim.loc[mask_win, "Humedad_max"].to_numpy(dtype=float) + delta_h,
        )
        df_sim.loc[mask_win, "Humedad_min"] = np.clip(
            df_sim.loc[mask_win, "Humedad_min"].to_numpy(dtype=float) + delta_h,
            1.0,
            humedad_objetivo_gkg,
        )
    elif humedad_relativa_pct is not None:
        t_ref = df_sim.loc[mask_win, "Temp_mean"].to_numpy(dtype=float)
        q_calc = calcular_humedad_especifica_gkg(
            t_ref, float(humedad_relativa_pct), float(presion_hpa)
        )
        humedad_objetivo_gkg = float(np.mean(q_calc))
        orig_hum = df_sim.loc[mask_win, "Humedad_mean"].to_numpy(dtype=float)
        delta_h = q_calc - orig_hum
        df_sim.loc[mask_win, "Humedad_mean"] = q_calc
        df_sim.loc[mask_win, "Humedad_max"] = np.maximum(
            q_calc,
            df_sim.loc[mask_win, "Humedad_max"].to_numpy(dtype=float) + delta_h,
        )
        df_sim.loc[mask_win, "Humedad_min"] = np.clip(
            df_sim.loc[mask_win, "Humedad_min"].to_numpy(dtype=float) + delta_h,
            1.0,
            q_calc,
        )

    df_sim = df_sim.drop(columns=["_fecha_dt"])

    if escala == "DIARIA":
        serie_sim = generar_serie_predicciones_diarias(df_sim, registry=reg)
    else:
        serie_sim = generar_serie_predicciones_semanales(df_sim, registry=reg)

    fechas_sim = pd.to_datetime(serie_sim["fecha"]).dt.date
    row_sim = serie_sim.loc[fechas_sim == fecha_obj].iloc[[-1]].copy()
    pred_sim = float(row_sim["prediccion"].iloc[0])
    eval_sim = reg.evaluar_alerta(pred_sim, escala)
    shap_sim = exp.explicar(
        X_row=row_sim.loc[:, list(contrato.features)],
        escala=escala,
        prediccion=pred_sim,
        top_n=top_n,
        registry=reg,
    )

    diferencia = pred_sim - pred_base
    variacion_pct = (
        ((pred_sim - pred_base) / pred_base) * 100.0 if pred_base > 0 else 0.0
    )

    def _extract_conditions(r: pd.DataFrame) -> dict[str, float]:
        cols = (
            "PM2.5_mean",
            "PM2.5_max",
            "SO2_mean",
            "SO2_max",
            "Temp_mean",
            "Temp_min",
            "DTR",
            "Humedad_mean",
        )
        return {c: round(float(r[c].iloc[0]), 4) for c in cols if c in r.columns}

    return {
        "escala": escala,
        "fecha_objetivo": fecha_obj.isoformat(),
        "ventana_exposicion_dias": int(ventana_exposicion_dias),
        "modelo": reg.arquitectura,
        "modo_inercia": str(row_base["modo_inercia"].iloc[0]),
        "dias_sin_dato_oficial": int(row_base["dias_sin_dato_oficial"].iloc[0]),
        "humedad_especifica_calculada_gkg": (
            round(humedad_objetivo_gkg, 4)
            if humedad_objetivo_gkg is not None
            else None
        ),
        "prediccion_base": round(pred_base, 4),
        "alerta_activa_base": bool(eval_base["alerta_activa"]),
        "nivel_riesgo_base": str(eval_base["nivel_riesgo"]),
        "prediccion_simulada": round(pred_sim, 4),
        "alerta_activa_simulada": bool(eval_sim["alerta_activa"]),
        "nivel_riesgo_simulada": str(eval_sim["nivel_riesgo"]),
        "diferencia_casos": round(diferencia, 4),
        "variacion_porcentual": round(variacion_pct, 2),
        "corte_calibrado_f1": eval_base["corte_calibrado_f1"],
        "umbral_alerta_p75": eval_base["umbral_alerta_p75"],
        "condiciones_base": _extract_conditions(row_base),
        "condiciones_simuladas": _extract_conditions(row_sim),
        "explicabilidad_base": shap_base,
        "explicabilidad_simulada": shap_sim,
    }


def registrar_prediccion_en_log(
    db: Session,
    escala: EscalaPrediccion,
    fecha_objetivo: date,
    prediccion: float,
    alerta_activa: bool,
    nivel_riesgo: str,
    modo_inercia: str,
    shap_payload: dict[str, Any] | None = None,
) -> PredictionLog:
    """Registra una instantánea auditable de predicción en predictions_log."""
    log_entry = PredictionLog(
        escala=escala,
        fecha_objetivo=fecha_objetivo,
        prediccion=float(prediccion),
        alerta_activa=bool(alerta_activa),
        nivel_riesgo=NivelRiesgo(nivel_riesgo),
        modo_inercia=ModoInercia(modo_inercia),
        shap_json=shap_payload,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry
