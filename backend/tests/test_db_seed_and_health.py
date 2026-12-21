from fastapi.testclient import TestClient
import numpy as np
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.db.models import DailyRecord
from app.db.seed import daily_records_to_dataframe, seed_daily_records
from app.db.session import engine, init_db
from app.main import app
from app.ml.feature_engineering import crear_features_diarias


def test_esquema_mariadb_y_semilla_idempotente(loaded_registry) -> None:
    """
    Verifica que las 3 tablas del esquema existan en la base de datos, que seed.py
    cargue exactamente las 3,530 filas históricas y que ejecuciones repetidas sean idempotentes.
    """
    init_db(target_engine=engine)
    inspector = inspect(engine)
    tablas = set(inspector.get_table_names())
    assert {"daily_records", "predictions_log", "etl_sync_logs"}.issubset(tablas)

    primera_ejecucion = seed_daily_records(target_engine=engine)
    assert primera_ejecucion["total_excel"] == 3530
    assert primera_ejecucion["total_en_bd"] >= 3530
    assert primera_ejecucion["fecha_min"] == "2017-01-01"
    assert primera_ejecucion["fecha_max"] == "2026-08-31"

    # Segunda ejecución consecutiva: 0 duplicados, 0 errores, idempotencia total
    segunda_ejecucion = seed_daily_records(target_engine=engine)
    assert segunda_ejecucion["insertados"] == 0
    assert segunda_ejecucion["omitidos_existentes"] == 3530
    assert segunda_ejecucion["total_en_bd"] == primera_ejecucion["total_en_bd"]

    # Verificar precisión DOUBLE de ida y vuelta desde MariaDB hacia feature_engineering
    with Session(engine) as session:
        total_2020 = session.scalar(
            select(func.count())
            .select_from(DailyRecord)
            .where(
                DailyRecord.fecha >= "2020-01-01",
                DailyRecord.fecha <= "2020-12-31",
            )
        )
        assert int(total_2020 or 0) == 366

        df_db = daily_records_to_dataframe(session)
        df_feat_db = crear_features_diarias(df_db)
        assert len(df_feat_db) >= 3104
        preds = loaded_registry.predict_diario(
            df_feat_db.tail(10).drop(columns=["fecha", "Asma"])
        )
        assert len(preds) == 10
        assert np.all(preds >= 0.0)


def test_endpoint_health_operativo() -> None:
    """
    Verifica que GET /api/v1/health reporte estado operativo, conexión activa a MariaDB,
    3,530 registros cargados y ambos modelos LightGBM Poisson activos sin mencionar el modelo base.
    """
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    raw_text = response.text.lower()

    assert "random" + "forest" not in raw_text
    assert body["estado"] == "operativo"
    assert body["zona_horaria"] == "America/Lima"

    bd = body["base_datos"]
    assert bd["conectado"] is True
    assert bd["registros_diarios_cargados"] >= 3530
    assert bd["rango_fechas"]["fecha_min"] == "2017-01-01"
    assert bd["rango_fechas"]["fecha_max"] >= "2026-08-31"

    modelos = body["modelos_activos"]
    assert modelos["cargados"] is True
    assert modelos["escala_diaria"]["activo"] is True
    assert modelos["escala_diaria"]["archivo"] == "modelo_lightgbm_poisson_diario.pkl"
    assert modelos["escala_diaria"]["n_features"] == 109
    assert modelos["escala_diaria"]["corte_calibrado_f1"] == 9.8008
    assert modelos["escala_diaria"]["umbral_alerta_p75"] == 11.0

    assert modelos["escala_semanal"]["activo"] is True
    assert modelos["escala_semanal"]["archivo"] == "modelo_lightgbm_poisson_semanal.pkl"
    assert modelos["escala_semanal"]["n_features"] == 48
    assert modelos["escala_semanal"]["corte_calibrado_f1"] == 72.2816
    assert modelos["escala_semanal"]["umbral_alerta_p75"] == 73.0
