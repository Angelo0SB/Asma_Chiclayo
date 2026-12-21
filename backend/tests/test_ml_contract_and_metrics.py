from pathlib import Path

from lightgbm import LGBMRegressor
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ml.feature_engineering import (
    DAILY_FEATURE_COLUMNS,
    WEEKLY_FEATURE_COLUMNS,
    calcular_humedad_especifica_gkg,
    crear_features_diarias,
    crear_features_semanales,
)


def test_carga_exclusiva_modelos_lightgbm_poisson(
    loaded_registry,
    settings,
    app_source_root: Path,
) -> None:
    """
    Verifica que únicamente existan y se carguen los 2 artefactos LightGBM Poisson
    y que el código de producción no contenga ninguna referencia al modelo base de contraste.
    """
    assert loaded_registry.is_loaded is True
    assert isinstance(loaded_registry.modelo_diario, LGBMRegressor)
    assert isinstance(loaded_registry.modelo_semanal, LGBMRegressor)

    assert loaded_registry.modelo_diario.get_params()["objective"] == "poisson"
    assert loaded_registry.modelo_semanal.get_params()["objective"] == "poisson"

    # Solo deben existir los 2 archivos .pkl oficiales en backend/models/
    pkl_files = sorted(p.name for p in settings.models_dir_path.glob("*.pkl"))
    assert pkl_files == [
        "modelo_lightgbm_poisson_diario.pkl",
        "modelo_lightgbm_poisson_semanal.pkl",
    ]

    # Umbrales oficiales del contrato
    assert loaded_registry.contrato_diario.umbral_alerta_p75 == 11.0
    assert loaded_registry.contrato_diario.corte_calibrado_f1 == 9.8008
    assert loaded_registry.contrato_semanal.umbral_alerta_p75 == 73.0
    assert loaded_registry.contrato_semanal.corte_calibrado_f1 == 72.2816

    # Cero referencias al modelo de contraste en todo backend/app/
    patrones_prohibidos = (
        "random" + "forest",
        "random" + " forest",
        "modelo_" + "rf",
        "corte_calibrado_f1_" + "rf",
        "hiperparametros_" + "rf",
    )
    for py_file in app_source_root.rglob("*.py"):
        contenido = py_file.read_text(encoding="utf-8").lower()
        for patron in patrones_prohibidos:
            assert patron not in contenido, (
                f"Referencia prohibida encontrada en {py_file.name}: {patron}"
            )


def test_coincidencia_exacta_1_a_1_columnas_features_y_metadata(
    seed_df: pd.DataFrame,
    raw_metadata: dict,
    loaded_registry,
) -> None:
    """
    Verifica coincidencia 1 a 1 en nombres y orden de las 109 variables diarias
    y las 48 variables semanales entre feature_engineering.py, metadata_modelos_app.json
    y model.feature_name_ de ambos artefactos .pkl.
    """
    df_diario = crear_features_diarias(seed_df)
    df_semanal = crear_features_semanales(seed_df)

    cols_generadas_diarias = [
        c for c in df_diario.columns if c not in ("fecha", "Asma")
    ]
    cols_generadas_semanales = [
        c for c in df_semanal.columns if c not in ("fecha", "Asma")
    ]

    meta_diarias = raw_metadata["escala_diaria"]["features"]
    meta_semanales = raw_metadata["escala_semanal"]["features"]

    assert len(cols_generadas_diarias) == 109
    assert cols_generadas_diarias == meta_diarias
    assert list(DAILY_FEATURE_COLUMNS) == meta_diarias
    assert list(loaded_registry.modelo_diario.feature_name_) == meta_diarias

    assert len(cols_generadas_semanales) == 48
    assert cols_generadas_semanales == meta_semanales
    assert list(WEEKLY_FEATURE_COLUMNS) == meta_semanales
    assert list(loaded_registry.modelo_semanal.feature_name_) == meta_semanales


def test_regla_anti_salto_temporal_exclusion_2020(seed_df: pd.DataFrame) -> None:
    """
    Garantiza que el año 2020 esté en el Excel semilla (366 días bisiestos), pero sea
    excluido estrictamente de las matrices de características sin contaminar 2021 con 2019.
    """
    fechas_raw = pd.to_datetime(seed_df["fecha"])
    assert len(seed_df) == 3530
    assert int((fechas_raw.dt.year == 2020).sum()) == 366

    df_diario = crear_features_diarias(seed_df)
    df_semanal = crear_features_semanales(seed_df)

    assert int((df_diario["fecha"].dt.year == 2020).sum()) == 0
    assert int((df_semanal["fecha"].dt.year == 2020).sum()) == 0
    assert len(df_diario) == 3104
    assert len(df_semanal) == 443

    # La primera fecha diaria válida post-2020 debe ser 2021-01-31 (tras ventana de 30 días en 2021)
    primera_post_2020 = df_diario[df_diario["fecha"].dt.year >= 2021].iloc[0]
    assert primera_post_2020["fecha"] == pd.Timestamp("2021-01-31")

    # Verificamos que Asma_lag1 en 2021-01-31 proviene de 2021-01-30 y no de 2019/2020
    asma_2021_01_30 = float(
        seed_df.loc[
            pd.to_datetime(seed_df["fecha"]) == pd.Timestamp("2021-01-30"),
            "Asma",
        ].iloc[0]
    )
    assert float(primera_post_2020["Asma_lag1"]) == asma_2021_01_30


def test_paridad_metricas_prueba_ciega_diaria_y_semanal(
    seed_df: pd.DataFrame,
    loaded_registry,
) -> None:
    """
    Evalúa ambos modelos LightGBM Poisson sobre el conjunto de prueba ciega oficial:
    - Escala diaria: fecha >= 2024-12-10 (630 días), RMSE ≈ 4.0246
    - Escala semanal: últimas 89 semanas epidemiológicas W-SUN (20 % final)
    """
    # 1. Prueba ciega diaria (630 días: 2024-12-10 al 2026-08-31)
    df_diario = crear_features_diarias(seed_df)
    te_d = df_diario[df_diario["fecha"] >= "2024-12-10"].reset_index(drop=True)
    assert len(te_d) == 630

    X_te_d = te_d.drop(columns=["fecha", "Asma"])
    y_te_d = te_d["Asma"].to_numpy(dtype=float)
    pred_d = loaded_registry.predict_diario(X_te_d)

    rmse_d = float(np.sqrt(mean_squared_error(y_te_d, pred_d)))
    mae_d = float(mean_absolute_error(y_te_d, pred_d))
    r2_d = float(r2_score(y_te_d, pred_d))

    assert round(rmse_d, 4) == 4.0246, f"RMSE diario inesperado: {rmse_d:.6f}"
    assert round(mae_d, 4) == 3.0962, f"MAE diario inesperado: {mae_d:.6f}"
    assert round(r2_d, 4) == 0.3228, f"R2 diario inesperado: {r2_d:.6f}"

    # 2. Prueba ciega semanal (últimas 89 semanas W-SUN de 443 totales)
    df_semanal = crear_features_semanales(seed_df)
    split_w = int(len(df_semanal) * 0.80)
    te_w = df_semanal.iloc[split_w:].reset_index(drop=True)
    assert len(te_w) == 89

    X_te_w = te_w.drop(columns=["fecha", "Asma"])
    y_te_w = te_w["Asma"].to_numpy(dtype=float)
    pred_w = loaded_registry.predict_semanal(X_te_w)

    rmse_w = float(np.sqrt(mean_squared_error(y_te_w, pred_w)))
    mae_w = float(mean_absolute_error(y_te_w, pred_w))
    r2_w = float(r2_score(y_te_w, pred_w))

    # Paridad exacta a 4 decimales con la salida oficial de Modelo_Predictivo_Asma_Chiclayo.ipynb
    assert round(rmse_w, 4) == 16.3790, f"RMSE semanal inesperado: {rmse_w:.6f}"
    assert round(mae_w, 4) == 12.8156, f"MAE semanal inesperado: {mae_w:.6f}"
    assert round(r2_w, 4) == 0.4758, f"R2 semanal inesperado: {r2_w:.6f}"


def test_conversion_psicrometrica_humedad_especifica() -> None:
    """Verifica que la conversión psicrométrica entregue valores físicos en g/kg (rango Chiclayo)."""
    # Condiciones típicas de Chiclayo: 22 °C, 78 % HR, 1012 hPa -> ~12.8 g/kg
    q = float(calcular_humedad_especifica_gkg(22.0, 78.0, 1012.0))
    assert 9.76 <= q <= 19.37
