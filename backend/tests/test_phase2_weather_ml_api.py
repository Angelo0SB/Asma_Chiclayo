from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
import httpx
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import DailyRecord, EtlSyncLog, FuenteAsma, FuenteClima
from app.db.session import engine
from app.main import app
from app.ml.explainer import THESIS_BLOCKS, shap_explainer
from app.ml.feature_engineering import calcular_humedad_especifica_gkg
from app.ml.model_registry import ModelRegistry
from app.ml.predictor import (
    generar_serie_predicciones_diarias,
    generar_serie_predicciones_semanales,
)
from app.services.open_meteo_service import OpenMeteoService


def test_conversion_psicrometrica_rango_chiclayo() -> None:
    """
    Valida la ecuación psicrométrica horaria para condiciones típicas de Chiclayo
    (18–29 °C, 65–90 % HR, presión real y fallback 1013.25 hPa), verificando que la
    humedad específica permanezca en el rango físico ~8 a 20 g/kg y DTR = max - min.
    """
    temps = np.array([18.5, 21.0, 25.0, 28.8])
    rhs = np.array([88.0, 82.0, 72.0, 66.0])
    presiones = np.array([1012.8, 1013.25, 1011.9, 1010.5])

    q_vals = calcular_humedad_especifica_gkg(temps, rhs, presiones)
    assert np.all(q_vals >= 8.0) and np.all(q_vals <= 20.0)

    q_fallback = float(calcular_humedad_especifica_gkg(22.0, 78.0))
    assert 12.0 <= q_fallback <= 14.0

    dtr = float(np.max(temps) - np.min(temps))
    assert np.isclose(dtr, 10.3, atol=1e-6)


def test_open_meteo_service_mock_costura_imputacion_y_proteccion_seed() -> None:
    """
    Prueba unitaria aislada (SQLite en memoria) del conector OpenMeteoService:
    - Costura archive + forecast sin huecos
    - Imputación diurna de cola cuando CAMS entrega None en horas finales
    - Protección estricta de filas MERRA2_SEED y conteos Asma existentes
    - Registro en etl_sync_logs
    """
    mem_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=mem_engine)

    today = datetime.now(ZoneInfo("America/Lima")).date()
    seed_day = today - timedelta(days=5)
    existing_open_day = today - timedelta(days=4)

    with Session(mem_engine) as session:
        session.add(
            DailyRecord(
                fecha=seed_day,
                asma=12,
                fuente_asma=FuenteAsma.SEED_TESIS,
                pm25_mean=11.1,
                pm25_max=15.0,
                pm25_min=7.0,
                so2_mean=0.3,
                so2_max=0.5,
                so2_min=0.1,
                temp_mean=22.0,
                temp_max=25.0,
                temp_min=19.0,
                dtr=6.0,
                humedad_mean=14.0,
                humedad_max=15.0,
                humedad_min=13.0,
                fuente_clima=FuenteClima.MERRA2_SEED,
            )
        )
        session.add(
            DailyRecord(
                fecha=existing_open_day,
                asma=9,
                fuente_asma=FuenteAsma.MANUAL_GERESA,
                pm25_mean=1.0,
                pm25_max=1.0,
                pm25_min=1.0,
                so2_mean=0.1,
                so2_max=0.1,
                so2_min=0.1,
                temp_mean=20.0,
                temp_max=21.0,
                temp_min=19.0,
                dtr=2.0,
                humedad_mean=12.0,
                humedad_max=12.5,
                humedad_min=11.5,
                fuente_clima=FuenteClima.OPEN_METEO_FORECAST,
            )
        )
        session.commit()

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        start_range = today - timedelta(days=5)
        end_range = today + timedelta(days=7)

        if "archive-api.open-meteo.com" in url:
            hrs = pd.date_range(
                datetime.combine(start_range, datetime.min.time()),
                datetime.combine(today - timedelta(days=2), datetime.min.time())
                + timedelta(hours=23),
                freq="h",
            )
            payload = {
                "hourly": {
                    "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                    "temperature_2m": [21.0 + 3.0 * np.sin(t.hour / 24 * 2 * np.pi) for t in hrs],
                    "relative_humidity_2m": [78.0 for _ in hrs],
                    "surface_pressure": [1012.5 for _ in hrs],
                }
            }
            return httpx.Response(200, json=payload)

        if "api.open-meteo.com/v1/forecast" in url:
            hrs = pd.date_range(
                datetime.combine(today - timedelta(days=3), datetime.min.time()),
                datetime.combine(end_range, datetime.min.time()) + timedelta(hours=23),
                freq="h",
            )
            payload = {
                "hourly": {
                    "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                    "temperature_2m": [22.0 + 2.5 * np.sin(t.hour / 24 * 2 * np.pi) for t in hrs],
                    "relative_humidity_2m": [76.0 for _ in hrs],
                    "surface_pressure": [None if t.hour == 0 else 1013.0 for t in hrs],
                }
            }
            return httpx.Response(200, json=payload)

        if "air-quality-api.open-meteo.com" in url:
            if "start_date" in request.url.params:
                hrs = pd.date_range(
                    datetime.combine(start_range, datetime.min.time()),
                    datetime.combine(today - timedelta(days=1), datetime.min.time())
                    + timedelta(hours=23),
                    freq="h",
                )
                payload = {
                    "hourly": {
                        "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                        "pm2_5": [10.0 + (t.hour % 6) for t in hrs],
                        "sulphur_dioxide": [0.7 for _ in hrs],
                    }
                }
                return httpx.Response(200, json=payload)

            hrs = pd.date_range(
                datetime.combine(today - timedelta(days=2), datetime.min.time()),
                datetime.combine(today + timedelta(days=6), datetime.min.time())
                + timedelta(hours=23),
                freq="h",
            )
            # Simular cola nula en las últimas 24h del pronóstico AQ
            pm_vals: list[float | None] = [
                None if t.date() >= today + timedelta(days=5) else 11.5 for t in hrs
            ]
            so2_vals: list[float | None] = [
                None if t.date() >= today + timedelta(days=5) else 0.8 for t in hrs
            ]
            return httpx.Response(
                200,
                json={
                    "hourly": {
                        "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                        "pm2_5": pm_vals,
                        "sulphur_dioxide": so2_vals,
                    }
                },
            )

        return httpx.Response(404, json={"error": True})

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_handler))
    service = OpenMeteoService(http_client=mock_client)

    with Session(mem_engine) as session:
        res = service.sync_weather(session, start_date=seed_day, forecast_days_ahead=7)
        assert res["estado"] == "COMPLETADO"
        assert res["protegidos_seed"] == 1
        assert res["total_dias_ventana"] == 13

        # Verificar protección de MERRA2_SEED
        row_seed = session.get(DailyRecord, seed_day)
        assert row_seed is not None
        assert row_seed.pm25_mean == 11.1
        assert row_seed.asma == 12

        # Verificar preservación de conteo manual Asma al actualizar clima
        row_open = session.get(DailyRecord, existing_open_day)
        assert row_open is not None
        assert row_open.asma == 9
        assert row_open.fuente_asma == FuenteAsma.MANUAL_GERESA
        assert row_open.fuente_clima == FuenteClima.OPEN_METEO_ARCHIVE

        # Verificar cobertura hasta hoy + 7 días y rango g/kg
        row_future = session.get(DailyRecord, today + timedelta(days=7))
        assert row_future is not None
        assert row_future.asma is None
        assert row_future.fuente_asma == FuenteAsma.PENDIENTE
        assert 8.0 <= row_future.humedad_mean <= 20.0

        log_count = session.scalar(select(func.count()).select_from(EtlSyncLog))
        assert int(log_count or 0) == 1


def test_inferencia_recursiva_y_semaforo_cuatro_niveles(
    seed_df: pd.DataFrame,
    loaded_registry: ModelRegistry,
) -> None:
    """
    Valida la transición REAL -> MIXTO -> RECURSIVO en días sin dato oficial y
    las fronteras exactas del semáforo de 4 niveles en ambas escalas.
    """
    df_sim = seed_df.tail(90).copy().reset_index(drop=True)
    df_sim["fecha"] = pd.to_datetime(df_sim["fecha"])
    df_sim["fuente_asma"] = "SEED_TESIS"
    df_sim["fuente_clima"] = "MERRA2_SEED"

    # Simular 35 días finales sin conteo oficial de asma
    df_sim.loc[df_sim.index[-35:], "Asma"] = np.nan
    df_sim.loc[df_sim.index[-35:], "fuente_asma"] = "PENDIENTE"

    serie_d = generar_serie_predicciones_diarias(df_sim, registry=loaded_registry)
    assert not serie_d.empty

    modos = serie_d["modo_inercia"].tolist()
    assert "REAL" in modos
    assert "MIXTO" in modos
    assert modos[-1] == "RECURSIVO"
    assert int(serie_d["dias_sin_dato_oficial"].iloc[-1]) == 35

    serie_w = generar_serie_predicciones_semanales(df_sim, registry=loaded_registry)
    assert not serie_w.empty
    assert serie_w["modo_inercia"].iloc[-1] == "RECURSIVO"

    # Semáforo diario: corte F1 = 9.8008, P75 = 11.0
    assert loaded_registry.evaluar_alerta(7.5, "DIARIA")["nivel_riesgo"] == "BAJO"
    assert loaded_registry.evaluar_alerta(7.5, "DIARIA")["alerta_activa"] is False
    assert loaded_registry.evaluar_alerta(8.5, "DIARIA")["nivel_riesgo"] == "MODERADO"
    assert loaded_registry.evaluar_alerta(8.5, "DIARIA")["alerta_activa"] is False
    assert loaded_registry.evaluar_alerta(10.2, "DIARIA")["nivel_riesgo"] == "ALERTA_CALIBRADA"
    assert loaded_registry.evaluar_alerta(10.2, "DIARIA")["alerta_activa"] is True
    assert loaded_registry.evaluar_alerta(11.5, "DIARIA")["nivel_riesgo"] == "ALERTA_ALTA_P75"
    assert loaded_registry.evaluar_alerta(11.5, "DIARIA")["alerta_activa"] is True

    # Semáforo semanal: corte F1 = 72.2816, P75 = 73.0
    assert loaded_registry.evaluar_alerta(50.0, "SEMANAL")["nivel_riesgo"] == "BAJO"
    assert loaded_registry.evaluar_alerta(60.0, "SEMANAL")["nivel_riesgo"] == "MODERADO"
    assert loaded_registry.evaluar_alerta(72.5, "SEMANAL")["nivel_riesgo"] == "ALERTA_CALIBRADA"
    assert loaded_registry.evaluar_alerta(75.0, "SEMANAL")["nivel_riesgo"] == "ALERTA_ALTA_P75"


def test_treeshap_aditividad_y_cuatro_bloques(
    seed_df: pd.DataFrame,
    loaded_registry: ModelRegistry,
) -> None:
    """Verifica TreeSHAP en espacio ln(ŷ), aditividad exacta y los 4 bloques de tesis."""
    df_in = seed_df.tail(60).copy().reset_index(drop=True)
    serie_d = generar_serie_predicciones_diarias(df_in, registry=loaded_registry)
    row = serie_d.iloc[[-1]]
    pred = float(row["prediccion"].iloc[0])
    X_row = row.loc[:, list(loaded_registry.contrato_diario.features)]

    exp_res = shap_explainer.explicar(
        X_row=X_row,
        escala="DIARIA",
        prediccion=pred,
        top_n=109,
        registry=loaded_registry,
    )
    assert exp_res["espacio_shap"] == "log_margin_ln_y"
    assert np.isclose(exp_res["verificacion_aditividad_casos"], pred, rtol=1e-3)

    bloques = [b["bloque"] for b in exp_res["resumen_bloques"]]
    assert tuple(bloques) == THESIS_BLOCKS
    suma_pct = sum(b["participacion_importancia_pct"] for b in exp_res["resumen_bloques"])
    assert np.isclose(suma_pct, 100.0, atol=0.1)

    top0 = exp_res["top_factores"][0]
    expected_pct = round((np.exp(top0["valor_shap"]) - 1.0) * 100.0, 2)
    assert np.isclose(top0["impacto_porcentual"], expected_pct, atol=0.05)


def test_cobertura_mariadb_open_meteo_sin_huecos() -> None:
    """
    Valida en la MariaDB real que daily_records cubra sin huecos desde 2017-01-01
    hasta hoy + 7 días y que la humedad específica de Open-Meteo esté en [8, 20] g/kg.
    """
    today = datetime.now(ZoneInfo("America/Lima")).date()
    expected_end = today + timedelta(days=7)

    with Session(engine) as session:
        fechas = session.scalars(
            select(DailyRecord.fecha).order_by(DailyRecord.fecha.asc())
        ).all()
        assert fechas[0] == date(2017, 1, 1)
        assert fechas[-1] >= expected_end

        # Verificar cero huecos desde 2026-09-01 hasta hoy + 7 días
        open_meteo_rows = session.scalars(
            select(DailyRecord)
            .where(
                DailyRecord.fecha >= date(2026, 9, 1),
                DailyRecord.fecha <= expected_end,
            )
            .order_by(DailyRecord.fecha.asc())
        ).all()
        expected_days = (expected_end - date(2026, 9, 1)).days + 1
        assert len(open_meteo_rows) == expected_days
        assert [r.fecha for r in open_meteo_rows] == [
            date(2026, 9, 1) + timedelta(days=k) for k in range(expected_days)
        ]
        for r in open_meteo_rows:
            assert 8.0 <= r.humedad_mean <= 20.0
            assert r.fuente_clima in {
                FuenteClima.OPEN_METEO_ARCHIVE,
                FuenteClima.OPEN_METEO_FORECAST,
            }


def test_endpoints_fase2_http_200_y_simulador_inmutable() -> None:
    """
    Valida todos los endpoints REST v1 nuevos contra la base de datos MariaDB real
    y garantiza que POST /api/v1/simulate no modifique ningún registro en daily_records.
    """
    today = datetime.now(ZoneInfo("America/Lima")).date()
    with Session(engine) as session:
        count_before = int(
            session.scalar(select(func.count()).select_from(DailyRecord)) or 0
        )
        max_updated_before = session.scalar(select(func.max(DailyRecord.updated_at)))

    with TestClient(app) as client:
        r_dash = client.get("/api/v1/dashboard/summary")
        assert r_dash.status_code == 200
        dash = r_dash.json()
        assert dash["modelo_activo"] == "LightGBM Poisson (Doble Escala)"
        assert len(dash["pronostico_7_dias"]) == 7
        assert dash["hoy"]["modo_inercia"] in {"REAL", "MIXTO", "RECURSIVO"}
        assert 8.0 <= dash["condiciones_ambientales_chiclayo"]["humedad_mean"] <= 20.0

        r_pd = client.get("/api/v1/predictions/daily?days=7")
        assert r_pd.status_code == 200
        assert r_pd.json()["total_dias"] == 7

        r_pw = client.get("/api/v1/predictions/weekly?weeks=12")
        assert r_pw.status_code == 200
        assert r_pw.json()["total_semanas"] == 12

        r_hd = client.get(
            "/api/v1/history/daily?start_date=2020-12-25&end_date=2021-02-05"
        )
        assert r_hd.status_code == 200
        hd = r_hd.json()
        assert hd["total_registros"] == 43
        reg_2020 = [r for r in hd["registros"] if r["fecha"].startswith("2020-")]
        assert len(reg_2020) == 7
        assert all(
            r["excluido_modelado_covid19"] is True and r["prediccion"] is None
            for r in reg_2020
        )

        r_hw = client.get("/api/v1/history/weekly")
        assert r_hw.status_code == 200
        assert r_hw.json()["total_semanas"] >= 443

        r_ed_seed = client.get("/api/v1/explain/daily/2026-08-31")
        assert r_ed_seed.status_code == 200
        assert r_ed_seed.json()["modo_inercia"] == "REAL"

        r_ed_hoy = client.get(f"/api/v1/explain/daily/{today.isoformat()}")
        assert r_ed_hoy.status_code == 200
        ed_hoy = r_ed_hoy.json()
        assert ed_hoy["explicacion"]["espacio_shap"] == "log_margin_ln_y"
        assert len(ed_hoy["explicacion"]["resumen_bloques"]) == 4

        r_ew = client.get("/api/v1/explain/weekly/2026-08-30")
        assert r_ew.status_code == 200
        assert len(r_ew.json()["explicacion"]["resumen_bloques"]) == 4

        # Simulador what-if con g/kg y con humedad relativa %
        r_sim_gkg = client.post(
            "/api/v1/simulate",
            json={
                "escala": "DIARIA",
                "fecha_base": today.isoformat(),
                "ventana_exposicion_dias": 7,
                "pm25_mean": 42.0,
                "dtr": 11.5,
                "humedad_mean": 11.0,
            },
        )
        assert r_sim_gkg.status_code == 200
        sim1 = r_sim_gkg.json()
        assert sim1["prediccion_base"] != sim1["prediccion_simulada"]

        r_sim_rh = client.post(
            "/api/v1/simulate",
            json={
                "escala": "SEMANAL",
                "ventana_exposicion_dias": 7,
                "pm25_mean": 35.0,
                "temp_mean": 24.0,
                "humedad_relativa_pct": 84.0,
            },
        )
        assert r_sim_rh.status_code == 200
        sim2 = r_sim_rh.json()
        assert 8.0 <= sim2["humedad_especifica_calculada_gkg"] <= 22.0

    with Session(engine) as session:
        count_after = int(
            session.scalar(select(func.count()).select_from(DailyRecord)) or 0
        )
        max_updated_after = session.scalar(select(func.max(DailyRecord.updated_at)))
        assert count_after == count_before
        assert max_updated_after == max_updated_before


def test_open_meteo_sync_solo_forecast_sin_archive_no_falla_ufunc_exp() -> None:
    """
    Regresión: cuando resolved_start > today - 2 (p. ej. segunda sincronización el mismo día),
    df_w_arch queda vacío y NO debe generar dtype=object ni fallar en np.exp.
    """
    today = datetime.now(ZoneInfo("America/Lima")).date()
    start_day = today - timedelta(days=1)
    end_day = today + timedelta(days=7)

    mem_engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=mem_engine)

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "archive-api.open-meteo.com" in url:
            raise AssertionError("No debería consultar archive-api en ventana solo forecast.")

        hrs = pd.date_range(
            datetime.combine(today - timedelta(days=7), datetime.min.time()),
            datetime.combine(end_day, datetime.min.time()) + timedelta(hours=23),
            freq="h",
        )
        if "api.open-meteo.com/v1/forecast" in url:
            return httpx.Response(
                200,
                json={
                    "hourly": {
                        "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                        "temperature_2m": [22.0 + 2.0 * np.sin(t.hour / 24 * 2 * np.pi) for t in hrs],
                        "relative_humidity_2m": [78.0 for _ in hrs],
                        "surface_pressure": [1012.5 for _ in hrs],
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "hourly": {
                    "time": [t.strftime("%Y-%m-%dT%H:%M") for t in hrs],
                    "pm2_5": [11.5 for _ in hrs],
                    "sulphur_dioxide": [0.8 for _ in hrs],
                }
            },
        )

    transport = httpx.MockTransport(_mock_handler)
    with httpx.Client(transport=transport) as client, Session(mem_engine) as session:
        service = OpenMeteoService(http_client=client)
        result = service.sync_weather(
            session,
            start_date=start_day,
            forecast_days_ahead=7,
        )

    assert result["estado"] == "COMPLETADO"
    assert result["dias_archivo"] == 0
    assert result["dias_pronostico"] == (end_day - start_day).days + 1
    assert 10.0 <= result["humedad_especifica_gkg_rango"]["min"] <= 22.0
