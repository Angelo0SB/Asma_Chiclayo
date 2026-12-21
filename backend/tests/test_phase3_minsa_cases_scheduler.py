from datetime import date
import io
from pathlib import Path
import tempfile
import zipfile

from fastapi.testclient import TestClient
import httpx
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import DailyRecord, EtlSyncLog, FuenteAsma, FuenteClima, TipoEtl
from app.db.session import engine
from app.main import app
from app.services.etl_locks import MINSA_SYNC_LOCK
from app.services.minsa_etl_service import MinsaCubeExtraction, MinsaEtlService
from app.services.scheduler_service import create_etl_scheduler


def _crear_registro_base(
    fecha_dt: date,
    asma: int | None,
    fuente_asma: FuenteAsma,
    pm25_mean: float = 11.5,
    fuente_clima: FuenteClima = FuenteClima.OPEN_METEO_ARCHIVE,
) -> DailyRecord:
    return DailyRecord(
        fecha=fecha_dt,
        asma=asma,
        fuente_asma=fuente_asma,
        pm25_mean=pm25_mean,
        pm25_max=pm25_mean + 3.0,
        pm25_min=max(1.0, pm25_mean - 3.0),
        so2_mean=0.45,
        so2_max=0.9,
        so2_min=0.2,
        temp_mean=22.5,
        temp_max=26.5,
        temp_min=19.0,
        dtr=7.5,
        humedad_mean=14.2,
        humedad_max=15.0,
        humedad_min=13.5,
        fuente_clima=fuente_clima,
    )


def test_minsa_etl_aislado_streaming_cero_explicito_hash_y_clima_auto(monkeypatch) -> None:
    """
    Prueba unitaria aislada (SQLite en memoria) del ETL MINSA:
    - Descarga en streaming + cálculo SHA-256 + limpieza de temporales minsa_etl_*
    - Regla asma=0 explícito (fuente_asma=MINSA_OFICIAL, nunca NULL) en fechas sin filas
    - Protección estricta de SEED_TESIS (<= 2026-08-31)
    - Sobrescritura de PENDIENTE y MANUAL_GERESA por MINSA_OFICIAL preservando clima
    - Autodisparo de weather_service si MINSA trae fechas sin clima previo
    - Deduplicación por SHA-256 (force=False omite; force=True reprocesa)
    """
    mem_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=mem_engine)

    with Session(mem_engine) as session:
        session.add(
            _crear_registro_base(
                date(2026, 8, 31),
                asma=4,
                fuente_asma=FuenteAsma.SEED_TESIS,
                pm25_mean=13.4924,
                fuente_clima=FuenteClima.MERRA2_SEED,
            )
        )
        session.add(
            _crear_registro_base(
                date(2026, 9, 1),
                asma=None,
                fuente_asma=FuenteAsma.PENDIENTE,
                pm25_mean=10.25,
            )
        )
        session.add(
            _crear_registro_base(
                date(2026, 9, 2),
                asma=7,
                fuente_asma=FuenteAsma.MANUAL_GERESA,
                pm25_mean=12.75,
            )
        )
        # 2026-09-03 y 2026-09-04 se dejan sin clima inicialmente para probar autodisparo
        session.commit()

    # Construir un payload ZIP sintético en memoria para verificar streaming + SHA-256
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/model/item.data", b"vertipaq-mock-payload")
    zip_bytes = buf.getvalue()

    def _mock_stream_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=zip_bytes,
            headers={
                "content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "content-disposition": 'attachment; filename="EMERGENCIAS 2016-2026.xlsx"',
                "last-modified": "Wed, 25 Nov 2026 16:04:56 GMT",
            },
        )

    class _FakeWeatherService:
        def __init__(self) -> None:
            self.calls: list[date | None] = []

        def sync_weather(self, db: Session, start_date: date | None = None, forecast_days_ahead: int = 7):
            self.calls.append(start_date)
            for dt_val in (date(2026, 9, 3), date(2026, 9, 4)):
                if db.get(DailyRecord, dt_val) is None:
                    db.add(
                        _crear_registro_base(
                            dt_val,
                            asma=None,
                            fuente_asma=FuenteAsma.PENDIENTE,
                            pm25_mean=14.1,
                        )
                    )
            db.flush()
            return {"estado": "COMPLETADO"}

    fake_weather = _FakeWeatherService()
    mock_http = httpx.Client(transport=httpx.MockTransport(_mock_stream_handler))
    service = MinsaEtlService(
        http_client=mock_http,
        weather_service=fake_weather,  # type: ignore[arg-type]
        zip_url="https://mock.minsa.gob.pe/emergencias.zip",
    )

    def _fake_extract(archive_path: Path, temp_dir: Path) -> MinsaCubeExtraction:
        # 2026-09-03 ausente en conteos -> debe quedar en asma=0 (MINSA_OFICIAL)
        return MinsaCubeExtraction(
            fecha_min_publicada=date(2016, 1, 1),
            fecha_max_publicada=date(2026, 9, 4),
            filas_totales_cubo=12345,
            codigos_cie_filtrados=["J450", "J459", "J46X"],
            ubigeos_chiclayo_count=20,
            ups_emergencia_count=19,
            conteos_diarios_asma={
                date(2026, 8, 31): 5,
                date(2026, 9, 1): 9,
                date(2026, 9, 2): 3,
                date(2026, 9, 4): 6,
            },
            estructura_archivo={"formato_detectado": "XLSX_POWER_PIVOT_VERTIPAQ"},
        )

    monkeypatch.setattr(service, "_extraer_cubo_vertipaq", _fake_extract)

    tmp_root = Path(tempfile.gettempdir())
    antes_tmp = {p.name for p in tmp_root.glob("minsa_etl_*")}

    with Session(mem_engine) as session:
        res1 = service.sync_minsa(session, force=False)
        assert res1["estado"] == "COMPLETADO"
        assert res1["omitido_por_hash"] is False
        assert res1["clima_sincronizado_automaticamente"] is True
        assert fake_weather.calls == [date(2026, 9, 3)]
        assert res1["dias_actualizados_minsa"] == 4
        assert res1["dias_con_cero_explicito"] == 1
        assert res1["sobrescritos_manual_geresa"] == 1
        assert res1["dias_protegidos_seed"] == 1

        # Verificar protección de SEED_TESIS y preservación de clima
        r_seed = session.get(DailyRecord, date(2026, 8, 31))
        assert r_seed is not None
        assert r_seed.asma == 4
        assert r_seed.fuente_asma == FuenteAsma.SEED_TESIS
        assert r_seed.pm25_mean == 13.4924

        r_sep2 = session.get(DailyRecord, date(2026, 9, 2))
        assert r_sep2 is not None
        assert r_sep2.asma == 3
        assert r_sep2.fuente_asma == FuenteAsma.MINSA_OFICIAL
        assert r_sep2.pm25_mean == 12.75

        r_sep3 = session.get(DailyRecord, date(2026, 9, 3))
        assert r_sep3 is not None
        assert r_sep3.asma == 0
        assert r_sep3.fuente_asma == FuenteAsma.MINSA_OFICIAL

        # Segunda ejecución con el mismo SHA-256 y force=False: debe omitir
        res2 = service.sync_minsa(session, force=False)
        assert res2["estado"] == "OMITIDO_SIN_CAMBIOS"
        assert res2["omitido_por_hash"] is True

        # Tercera ejecución con force=True: debe reprocesar
        res3 = service.sync_minsa(session, force=True)
        assert res3["estado"] == "COMPLETADO"
        assert res3["omitido_por_hash"] is False

        total_logs = int(
            session.scalar(select(func.count()).select_from(EtlSyncLog)) or 0
        )
        assert total_logs == 3

    despues_tmp = {p.name for p in tmp_root.glob("minsa_etl_*")}
    assert despues_tmp == antes_tmp


def test_casos_manuales_csv_proteccion_y_logs_en_api() -> None:
    """
    Valida contra MariaDB real:
    - Bloqueo HTTP 409 al intentar sobrescribir SEED_TESIS o MINSA_OFICIAL sin bandera
    - Registro manual y carga CSV con fuente MANUAL_GERESA en días PENDIENTE (restaurando al final)
    - Endpoint paginado GET /api/v1/sync/logs con filtro por tipo
    - Lock anti-concurrencia HTTP 409 en POST /api/v1/sync/minsa
    """
    test_dates = [date(2026, 11, 20), date(2026, 11, 21), date(2026, 11, 22)]
    with Session(engine) as session:
        prev_states = {}
        for d in test_dates:
            rec = session.get(DailyRecord, d)
            assert rec is not None
            prev_states[d] = (rec.asma, rec.fuente_asma)

    try:
        with TestClient(app) as client:
            # 1. Bloqueo de sobrescritura sobre SEED_TESIS (2026-08-31) y MINSA_OFICIAL (2026-10-15)
            r_block_seed = client.post(
                "/api/v1/cases/manual",
                json={"fecha": "2026-08-31", "asma": 99},
            )
            assert r_block_seed.status_code == 409

            r_block_minsa = client.post(
                "/api/v1/cases/manual",
                json={"fecha": "2026-10-15", "asma": 99},
            )
            assert r_block_minsa.status_code == 409

            # 2. Registro manual exitoso en fecha PENDIENTE (2026-11-20)
            r_manual = client.post(
                "/api/v1/cases/manual",
                json={"registros": [{"fecha": "2026-11-20", "asma": 6}]},
            )
            assert r_manual.status_code == 200
            body_m = r_manual.json()
            assert body_m["procesados"] == 1
            assert body_m["registros_actualizados"][0]["fuente_actual"] == "MANUAL_GERESA"

            # 3. Carga CSV exitosa en fechas PENDIENTE (2026-11-21 y 2026-11-22)
            csv_content = "fecha,asma\n2026-11-21,8\n2026-11-22,5\n".encode("utf-8")
            r_csv = client.post(
                "/api/v1/cases/upload-csv",
                files={"file": ("brecha_geresa.csv", csv_content, "text/csv")},
            )
            assert r_csv.status_code == 200
            body_c = r_csv.json()
            assert body_c["procesados"] == 2
            assert all(
                item["fuente_actual"] == "MANUAL_GERESA"
                for item in body_c["registros_actualizados"]
            )

            # 4. Historial paginado de logs ETL
            r_logs = client.get("/api/v1/sync/logs?page=1&page_size=10&tipo=MINSA_ZIP")
            assert r_logs.status_code == 200
            logs_data = r_logs.json()
            assert logs_data["total"] >= 1
            assert all(item["tipo"] == "MINSA_ZIP" for item in logs_data["items"])

            # 5. Lock anti-concurrencia en /api/v1/sync/minsa
            acquired = MINSA_SYNC_LOCK.acquire(blocking=False)
            assert acquired is True
            try:
                r_locked = client.post("/api/v1/sync/minsa")
                assert r_locked.status_code == 409
            finally:
                MINSA_SYNC_LOCK.release()
    finally:
        # Restaurar estado original en MariaDB
        with Session(engine) as session:
            for d, (old_asma, old_fuente) in prev_states.items():
                rec = session.get(DailyRecord, d)
                if rec is not None:
                    rec.asma = old_asma
                    rec.fuente_asma = old_fuente
            session.commit()


def test_apscheduler_jobs_diarios_configurados() -> None:
    """Verifica que APScheduler registre ambos cron diarios en America/Lima."""
    scheduler = create_etl_scheduler()
    jobs = {job.id: job for job in scheduler.get_jobs()}
    assert set(jobs.keys()) == {"sync_open_meteo_daily", "sync_minsa_daily"}
    assert str(scheduler.timezone) == "America/Lima"

    scheduler.start()
    try:
        assert scheduler.running is True
        assert jobs["sync_minsa_daily"].next_run_time is not None
        assert jobs["sync_open_meteo_daily"].next_run_time is not None
    finally:
        scheduler.shutdown(wait=False)


def test_estado_real_mariadb_post_sync_minsa() -> None:
    """
    Valida en la MariaDB real que la sincronización MINSA haya cubierto sin huecos
    desde 2026-09-01 hasta 2026-10-31 con fuente MINSA_OFICIAL, protegiendo
    SEED_TESIS y reduciendo dias_sin_dato_oficial_hoy en /dashboard/summary.
    """
    with Session(engine) as session:
        seed_row = session.get(DailyRecord, date(2026, 8, 31))
        assert seed_row is not None
        assert seed_row.fuente_asma == FuenteAsma.SEED_TESIS
        assert seed_row.asma == 4

        minsa_rows = session.scalars(
            select(DailyRecord)
            .where(DailyRecord.fuente_asma == FuenteAsma.MINSA_OFICIAL)
            .order_by(DailyRecord.fecha.asc())
        ).all()
        assert len(minsa_rows) >= 61
        assert minsa_rows[0].fecha == date(2026, 9, 1)
        assert minsa_rows[-1].fecha >= date(2026, 10, 31)
        assert all(r.asma is not None and r.asma >= 0 for r in minsa_rows)
        assert any(r.asma == 0 for r in minsa_rows)

        completed_minsa_logs = int(
            session.scalar(
                select(func.count())
                .select_from(EtlSyncLog)
                .where(
                    EtlSyncLog.tipo == TipoEtl.MINSA_ZIP,
                    EtlSyncLog.estado == "COMPLETADO",
                )
            )
            or 0
        )
        assert completed_minsa_logs >= 1

    with TestClient(app) as client:
        r_dash = client.get("/api/v1/dashboard/summary")
        assert r_dash.status_code == 200
        dash = r_dash.json()
        estado = dash["estado_datos"]
        assert estado["ultima_fecha_asma_oficial"] >= "2026-10-31"
        assert estado["dias_sin_dato_oficial_hoy"] < 100
        assert estado["estado_ultima_sincronizacion_minsa"] is not None


def test_minsa_head_precheck_omite_descarga_si_etag_no_cambio() -> None:
    """
    Si el servidor MINSA responde HEAD con la misma firma ETag/Last-Modified/Content-Length
    ya registrada, sync_minsa(force=False) debe omitir el GET de 170 MB y responder al instante.
    """
    mem_engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=mem_engine)

    etag_val = "abc123minsatag"
    last_mod = "Wed, 25 Nov 2026 16:04:56 GMT"
    content_len = "169522678"
    marker = f"[HEAD:ETag={etag_val}|LM={last_mod}|Bytes={content_len}]"

    with Session(mem_engine) as session:
        session.add(
            DailyRecord(
                fecha=date(2026, 9, 1),
                asma=5,
                fuente_asma=FuenteAsma.MINSA_OFICIAL,
                pm25_mean=12.0,
                pm25_max=15.0,
                pm25_min=9.0,
                so2_mean=0.4,
                so2_max=0.6,
                so2_min=0.2,
                temp_mean=22.0,
                temp_max=25.0,
                temp_min=19.0,
                dtr=6.0,
                humedad_mean=13.5,
                humedad_max=14.5,
                humedad_min=12.5,
                fuente_clima=FuenteClima.OPEN_METEO_ARCHIVE,
            )
        )
        session.add(
            EtlSyncLog(
                tipo=TipoEtl.MINSA_ZIP,
                estado="COMPLETADO",
                sha256="f" * 64,
                filas_procesadas=61,
                detalle=f"Sincronización MINSA completada. {marker}",
            )
        )
        session.commit()

    def _mock_head_only(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(
                200,
                headers={
                    "etag": f'"{etag_val}"',
                    "last-modified": last_mod,
                    "content-length": content_len,
                    "content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                },
            )
        raise AssertionError("No debía ejecutar descarga GET cuando la cabecera HEAD no cambió.")

    transport = httpx.MockTransport(_mock_head_only)
    with httpx.Client(transport=transport) as client, Session(mem_engine) as session:
        service = MinsaEtlService(http_client=client)
        res = service.sync_minsa(session, force=False)

    assert res["estado"] == "OMITIDO_SIN_CAMBIOS"
    assert res["omitido_por_hash"] is True
    assert res["bytes_descargados"] == 0
    assert res["sha256"] == "f" * 64


def test_minsa_reintentos_y_mensaje_claro_ante_corte_reunis() -> None:
    """
    Valida que _descargar_streaming_a_disco se recupere ante un corte transitorio
    de MINSA REUNIS y muestre un mensaje claro en español si agota los reintentos.
    """
    import pytest

    # Escenario 1: primer intento se desconecta, segundo responde 200 OK
    attempts = {"count": 0}

    def _flaky_handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return httpx.Response(200, content=b"contenido_ok_minsa")

    with tempfile.TemporaryDirectory() as tmpdir:
        dest = Path(tmpdir) / "payload.bin"
        with httpx.Client(transport=httpx.MockTransport(_flaky_handler)) as client:
            service = MinsaEtlService(
                http_client=client,
                max_download_retries=3,
                retry_delay_seconds=0.0,
            )
            sha, size, _ = service._descargar_streaming_a_disco(dest)
        assert attempts["count"] == 2
        assert size == len(b"contenido_ok_minsa")
        assert len(sha) == 64

    # Escenario 2: todos los intentos fallan -> mensaje claro en español
    attempts_fail = {"count": 0}

    def _always_disconnect(request: httpx.Request) -> httpx.Response:
        attempts_fail["count"] += 1
        raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

    with tempfile.TemporaryDirectory() as tmpdir:
        dest = Path(tmpdir) / "payload_fail.bin"
        with httpx.Client(transport=httpx.MockTransport(_always_disconnect)) as client:
            service = MinsaEtlService(
                http_client=client,
                max_download_retries=3,
                retry_delay_seconds=0.0,
            )
            with pytest.raises(RuntimeError) as exc_info:
                service._descargar_streaming_a_disco(dest)
        msg = str(exc_info.value)
        assert attempts_fail["count"] == 3
        assert "El servidor externo de MINSA REUNIS no respondió" in msg
        assert "Server disconnected" not in msg
