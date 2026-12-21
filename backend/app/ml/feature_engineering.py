from collections.abc import Sequence

import numpy as np
import pandas as pd

# Mapeo opcional desde columnas snake_case de MariaDB al contrato canónico ML
DB_TO_ML_COLUMN_MAP: dict[str, str] = {
    "asma": "Asma",
    "pm25_mean": "PM2.5_mean",
    "pm25_max": "PM2.5_max",
    "pm25_min": "PM2.5_min",
    "so2_mean": "SO2_mean",
    "so2_max": "SO2_max",
    "so2_min": "SO2_min",
    "temp_mean": "Temp_mean",
    "temp_max": "Temp_max",
    "temp_min": "Temp_min",
    "dtr": "DTR",
    "humedad_mean": "Humedad_mean",
    "humedad_max": "Humedad_max",
    "humedad_min": "Humedad_min",
}

RAW_DAILY_COLUMNS: tuple[str, ...] = (
    "fecha",
    "Asma",
    "PM2.5_mean",
    "PM2.5_max",
    "PM2.5_min",
    "SO2_mean",
    "SO2_max",
    "SO2_min",
    "Temp_mean",
    "Temp_max",
    "Temp_min",
    "DTR",
    "Humedad_mean",
    "Humedad_max",
    "Humedad_min",
)

# Orden exacto de las 109 características diarias (contrato metadata_modelos_app.json)
DAILY_FEATURE_COLUMNS: tuple[str, ...] = (
    "PM2.5_mean",
    "PM2.5_max",
    "PM2.5_min",
    "SO2_mean",
    "SO2_max",
    "SO2_min",
    "Temp_mean",
    "Temp_max",
    "Temp_min",
    "DTR",
    "Humedad_mean",
    "Humedad_max",
    "Humedad_min",
    "PM2.5_mean_lag1",
    "PM2.5_mean_lag2",
    "PM2.5_mean_lag3",
    "PM2.5_mean_lag5",
    "PM2.5_mean_lag7",
    "PM2.5_mean_roll3",
    "PM2.5_mean_roll7",
    "PM2.5_mean_roll15",
    "PM2.5_mean_roll30",
    "PM2.5_max_lag1",
    "PM2.5_max_lag2",
    "PM2.5_max_lag3",
    "PM2.5_max_lag5",
    "PM2.5_max_lag7",
    "PM2.5_max_roll3",
    "PM2.5_max_roll7",
    "PM2.5_max_roll15",
    "PM2.5_max_roll30",
    "SO2_mean_lag1",
    "SO2_mean_lag2",
    "SO2_mean_lag3",
    "SO2_mean_lag5",
    "SO2_mean_lag7",
    "SO2_mean_roll3",
    "SO2_mean_roll7",
    "SO2_mean_roll15",
    "SO2_mean_roll30",
    "SO2_max_lag1",
    "SO2_max_lag2",
    "SO2_max_lag3",
    "SO2_max_lag5",
    "SO2_max_lag7",
    "SO2_max_roll3",
    "SO2_max_roll7",
    "SO2_max_roll15",
    "SO2_max_roll30",
    "Temp_mean_lag1",
    "Temp_mean_lag2",
    "Temp_mean_lag3",
    "Temp_mean_lag5",
    "Temp_mean_lag7",
    "Temp_mean_roll3",
    "Temp_mean_roll7",
    "Temp_mean_roll15",
    "Temp_mean_roll30",
    "Temp_min_lag1",
    "Temp_min_lag2",
    "Temp_min_lag3",
    "Temp_min_lag5",
    "Temp_min_lag7",
    "Temp_min_roll3",
    "Temp_min_roll7",
    "Temp_min_roll15",
    "Temp_min_roll30",
    "DTR_lag1",
    "DTR_lag2",
    "DTR_lag3",
    "DTR_lag5",
    "DTR_lag7",
    "DTR_roll3",
    "DTR_roll7",
    "DTR_roll15",
    "DTR_roll30",
    "Humedad_mean_lag1",
    "Humedad_mean_lag2",
    "Humedad_mean_lag3",
    "Humedad_mean_lag5",
    "Humedad_mean_lag7",
    "Humedad_mean_roll3",
    "Humedad_mean_roll7",
    "Humedad_mean_roll15",
    "Humedad_mean_roll30",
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
    "dia_semana",
    "mes",
    "dia_anio",
    "es_lunes",
    "es_finde",
    "dia_sem_sin",
    "dia_sem_cos",
    "mes_sin",
    "mes_cos",
)

# Orden exacto de las 48 características semanales W-SUN (contrato metadata_modelos_app.json)
WEEKLY_FEATURE_COLUMNS: tuple[str, ...] = (
    "PM2.5_mean",
    "PM2.5_max",
    "SO2_mean",
    "SO2_max",
    "Temp_mean",
    "Temp_min",
    "DTR",
    "Humedad_mean",
    "PM2.5_mean_lag1",
    "PM2.5_mean_lag2",
    "PM2.5_mean_lag3",
    "PM2.5_mean_lag4",
    "PM2.5_mean_roll4",
    "PM2.5_max_lag1",
    "PM2.5_max_lag2",
    "PM2.5_max_lag3",
    "PM2.5_max_lag4",
    "PM2.5_max_roll4",
    "SO2_mean_lag1",
    "SO2_mean_lag2",
    "SO2_mean_lag3",
    "SO2_mean_lag4",
    "SO2_mean_roll4",
    "Temp_mean_lag1",
    "Temp_mean_lag2",
    "Temp_mean_lag3",
    "Temp_mean_lag4",
    "Temp_mean_roll4",
    "DTR_lag1",
    "DTR_lag2",
    "DTR_lag3",
    "DTR_lag4",
    "DTR_roll4",
    "Humedad_mean_lag1",
    "Humedad_mean_lag2",
    "Humedad_mean_lag3",
    "Humedad_mean_lag4",
    "Humedad_mean_roll4",
    "Asma_lag1",
    "Asma_lag2",
    "Asma_lag3",
    "Asma_lag4",
    "Asma_roll4",
    "Asma_ewm4",
    "mes",
    "sem_anio",
    "sem_sin",
    "sem_cos",
)


def calcular_humedad_especifica_gkg(
    temp_c: float | np.ndarray | pd.Series,
    rh_pct: float | np.ndarray | pd.Series,
    pressure_hpa: float | np.ndarray | pd.Series = 1013.25,
) -> float | np.ndarray | pd.Series:
    """
    Convierte humedad relativa (%) y temperatura (°C) a humedad específica q (g/kg)
    mediante la ecuación psicrométrica de Bolton/Tetens requerida por el modelo.
    """
    if isinstance(temp_c, pd.Series):
        t: float | np.ndarray | pd.Series = pd.to_numeric(temp_c, errors="coerce").astype(float)
    elif isinstance(temp_c, np.ndarray):
        t = np.asarray(temp_c, dtype=float)
    else:
        t = float(temp_c)

    if isinstance(rh_pct, pd.Series):
        rh: float | np.ndarray | pd.Series = pd.to_numeric(rh_pct, errors="coerce").astype(float)
    elif isinstance(rh_pct, np.ndarray):
        rh = np.asarray(rh_pct, dtype=float)
    else:
        rh = float(rh_pct)

    if isinstance(pressure_hpa, pd.Series):
        p: float | np.ndarray | pd.Series = pd.to_numeric(pressure_hpa, errors="coerce").astype(float)
    elif isinstance(pressure_hpa, np.ndarray):
        p = np.asarray(pressure_hpa, dtype=float)
    else:
        p = float(pressure_hpa)

    es = 6.112 * np.exp((17.67 * t) / (t + 243.5))
    e = (rh / 100.0) * es
    q_gkg = 1000.0 * (0.622 * e) / (p - 0.378 * e)
    return q_gkg


def _normalizar_dataframe_entrada(df: pd.DataFrame) -> pd.DataFrame:
    """Estandariza nombres de columnas y ordena cronológicamente antes de calcular rezagos."""
    d = df.rename(columns=DB_TO_ML_COLUMN_MAP).copy()
    missing = [c for c in RAW_DAILY_COLUMNS if c not in d.columns]
    if missing:
        raise ValueError(
            f"Faltan columnas base para ingeniería de características: {missing}"
        )
    d = d.loc[:, list(RAW_DAILY_COLUMNS)].copy()
    d["fecha"] = pd.to_datetime(d["fecha"])
    return d.sort_values("fecha").reset_index(drop=True)


def _separar_bloques_anti_salto_2020(d: pd.DataFrame) -> list[pd.DataFrame]:
    """
    Separa estrictamente los bloques <= 2019 y >= 2021, excluyendo el año 2020
    para impedir saltos artificiales de rezagos y ventanas móviles.
    """
    bloques: list[pd.DataFrame] = []
    pre_2020 = d[d["fecha"].dt.year <= 2019]
    if not pre_2020.empty:
        bloques.append(pre_2020.reset_index(drop=True))
    post_2020 = d[d["fecha"].dt.year >= 2021]
    if not post_2020.empty:
        bloques.append(post_2020.reset_index(drop=True))
    return bloques


def _crear_features_diarias_bloque(
    bloque: pd.DataFrame,
    target_features: list[str],
    require_target: bool = True,
) -> pd.DataFrame:
    """Replica línea por línea la función crear_features_diarias del notebook oficial."""
    d = bloque.copy().sort_values("fecha").reset_index(drop=True)
    env_cols = [
        "PM2.5_mean",
        "PM2.5_max",
        "SO2_mean",
        "SO2_max",
        "Temp_mean",
        "Temp_min",
        "DTR",
        "Humedad_mean",
    ]
    for col in env_cols:
        for l in [1, 2, 3, 5, 7]:
            d[f"{col}_lag{l}"] = d[col].shift(l)
        d[f"{col}_roll3"] = d[col].shift(1).rolling(3).mean()
        d[f"{col}_roll7"] = d[col].shift(1).rolling(7).mean()
        d[f"{col}_roll15"] = d[col].shift(1).rolling(15).mean()
        d[f"{col}_roll30"] = d[col].shift(1).rolling(30).mean()

    for l in range(1, 8):
        d[f"Asma_lag{l}"] = d["Asma"].shift(l)
    d["Asma_roll3"] = d["Asma"].shift(1).rolling(3).mean()
    d["Asma_roll7"] = d["Asma"].shift(1).rolling(7).mean()
    d["Asma_roll14"] = d["Asma"].shift(1).rolling(14).mean()
    d["Asma_roll30"] = d["Asma"].shift(1).rolling(30).mean()
    d["Asma_ewm7"] = d["Asma"].shift(1).ewm(span=7, adjust=False).mean()
    d["Asma_ewm14"] = d["Asma"].shift(1).ewm(span=14, adjust=False).mean()
    d["Asma_std7"] = d["Asma"].shift(1).rolling(7).std()
    d["Asma_same_dow_4w"] = (
        d["Asma"].shift(7)
        + d["Asma"].shift(14)
        + d["Asma"].shift(21)
        + d["Asma"].shift(28)
    ) / 4.0

    d["dia_semana"] = d["fecha"].dt.dayofweek
    d["mes"] = d["fecha"].dt.month
    d["dia_anio"] = d["fecha"].dt.dayofyear
    d["es_lunes"] = (d["dia_semana"] == 0).astype(int)
    d["es_finde"] = (d["dia_semana"] >= 5).astype(int)
    d["dia_sem_sin"] = np.sin(2 * np.pi * d["dia_semana"] / 7.0)
    d["dia_sem_cos"] = np.cos(2 * np.pi * d["dia_semana"] / 7.0)
    d["mes_sin"] = np.sin(2 * np.pi * d["mes"] / 12.0)
    d["mes_cos"] = np.cos(2 * np.pi * d["mes"] / 12.0)

    d = d.loc[:, ["fecha", "Asma", *target_features]]
    if require_target:
        return d.dropna().reset_index(drop=True)
    return d.dropna(subset=target_features).reset_index(drop=True)


def crear_features_diarias(
    df: pd.DataFrame,
    feature_order: Sequence[str] | None = None,
    require_target: bool = True,
) -> pd.DataFrame:
    """
    Genera la matriz diaria con las 109 características exactas del contrato ML,
    respetando .shift(1) en ventanas móviles/exponenciales y la separación
    estricta entre los bloques <= 2019 y >= 2021 (excluyendo 2020).
    """
    target_features = (
        list(feature_order)
        if feature_order is not None
        else list(DAILY_FEATURE_COLUMNS)
    )
    base_df = _normalizar_dataframe_entrada(df)
    bloques = _separar_bloques_anti_salto_2020(base_df)
    if not bloques:
        return pd.DataFrame(columns=["fecha", "Asma", *target_features])

    procesados = [
        _crear_features_diarias_bloque(
            bloque,
            target_features=target_features,
            require_target=require_target,
        )
        for bloque in bloques
    ]
    return pd.concat(procesados, ignore_index=True)


def _crear_features_semanales_bloque(
    sub_df: pd.DataFrame,
    target_features: list[str],
    require_target: bool = True,
) -> pd.DataFrame:
    """Replica línea por línea la función crear_features_semanales (W-SUN) del notebook oficial."""
    if require_target:
        d = (
            sub_df.set_index("fecha")
            .resample("W-SUN")
            .agg(
                {
                    "Asma": ["sum", "count"],
                    "PM2.5_mean": "mean",
                    "PM2.5_max": "max",
                    "SO2_mean": "mean",
                    "SO2_max": "max",
                    "Temp_mean": "mean",
                    "Temp_min": "min",
                    "DTR": "mean",
                    "Humedad_mean": "mean",
                }
            )
        )
        d.columns = [
            "Asma",
            "dias_en_sem",
            "PM2.5_mean",
            "PM2.5_max",
            "SO2_mean",
            "SO2_max",
            "Temp_mean",
            "Temp_min",
            "DTR",
            "Humedad_mean",
        ]
    else:
        resampled = sub_df.set_index("fecha").resample("W-SUN")
        d = resampled.agg(
            {
                "PM2.5_mean": ["count", "mean"],
                "PM2.5_max": "max",
                "SO2_mean": "mean",
                "SO2_max": "max",
                "Temp_mean": "mean",
                "Temp_min": "min",
                "DTR": "mean",
                "Humedad_mean": "mean",
            }
        )
        d.columns = [
            "dias_en_sem",
            "PM2.5_mean",
            "PM2.5_max",
            "SO2_mean",
            "SO2_max",
            "Temp_mean",
            "Temp_min",
            "DTR",
            "Humedad_mean",
        ]
        d.insert(0, "Asma", resampled["Asma"].sum(min_count=7))

    d = d.reset_index()
    d = d[d["dias_en_sem"] == 7].drop(columns=["dias_en_sem"]).reset_index(drop=True)

    for col in [
        "PM2.5_mean",
        "PM2.5_max",
        "SO2_mean",
        "Temp_mean",
        "DTR",
        "Humedad_mean",
    ]:
        for l in [1, 2, 3, 4]:
            d[f"{col}_lag{l}"] = d[col].shift(l)
        d[f"{col}_roll4"] = d[col].shift(1).rolling(4).mean()

    for l in [1, 2, 3, 4]:
        d[f"Asma_lag{l}"] = d["Asma"].shift(l)
    d["Asma_roll4"] = d["Asma"].shift(1).rolling(4).mean()
    d["Asma_ewm4"] = d["Asma"].shift(1).ewm(span=4, adjust=False).mean()

    d["mes"] = d["fecha"].dt.month
    d["sem_anio"] = d["fecha"].dt.isocalendar().week.astype(int)
    d["sem_sin"] = np.sin(2 * np.pi * d["sem_anio"] / 52.0)
    d["sem_cos"] = np.cos(2 * np.pi * d["sem_anio"] / 52.0)

    d = d.loc[:, ["fecha", "Asma", *target_features]]
    if require_target:
        return d.dropna().reset_index(drop=True)
    return d.dropna(subset=target_features).reset_index(drop=True)


def crear_features_semanales(
    df: pd.DataFrame,
    feature_order: Sequence[str] | None = None,
    require_target: bool = True,
) -> pd.DataFrame:
    """
    Genera la matriz de Semana Epidemiológica (W-SUN, semanas completas de 7 días)
    con las 48 características exactas del contrato ML, respetando .shift(1) y
    la separación estricta entre <= 2019 y >= 2021 (excluyendo 2020).
    """
    target_features = (
        list(feature_order)
        if feature_order is not None
        else list(WEEKLY_FEATURE_COLUMNS)
    )
    base_df = _normalizar_dataframe_entrada(df)
    bloques = _separar_bloques_anti_salto_2020(base_df)
    if not bloques:
        return pd.DataFrame(columns=["fecha", "Asma", *target_features])

    procesados = [
        _crear_features_semanales_bloque(
            bloque,
            target_features=target_features,
            require_target=require_target,
        )
        for bloque in bloques
    ]
    return pd.concat(procesados, ignore_index=True)
