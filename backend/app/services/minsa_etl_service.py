from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
import logging
from pathlib import Path
import shutil
import tempfile
import time
from typing import Any
import zipfile

import httpx
import pandas as pd
from pbixray import PBIXRay
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import DailyRecord, EtlSyncLog, FuenteAsma, TipoEtl
from app.db.seed import load_seed_dataframe
from app.services.open_meteo_service import OpenMeteoService

logger = logging.getLogger(__name__)

SEED_CUTOFF_DATE = date(2026, 8, 31)
LIVE_MINSA_START_DATE = date(2026, 9, 1)
STREAM_CHUNK_BYTES = 262_144
VERTIPAQ_CHUNK_ROWS = 500_000
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; VigilanciaAsmaChiclayo/1.0)"
TRANSIENT_HTTP_ERRORS = (
    httpx.RemoteProtocolError,
    httpx.ConnectError,
    httpx.ReadTimeout,
    httpx.ConnectTimeout,
    httpx.ReadError,
)


@dataclass
class MinsaCubeExtraction:
    """Resultado consolidado del parseo por bloques del cubo oficial de emergencias MINSA."""

    fecha_min_publicada: date
    fecha_max_publicada: date
    filas_totales_cubo: int
    codigos_cie_filtrados: list[str]
    ubigeos_chiclayo_count: int
    ups_emergencia_count: int
    conteos_diarios_asma: dict[date, int]
    estructura_archivo: dict[str, Any]


class MinsaEtlService:
    """
    Servicio ETL de bajo consumo de memoria para el cubo oficial de emergencias MINSA
    (Power Pivot / VertiPaq embebido en EMERGENCIAS 2016-2026.xlsx).
    """

    def __init__(
        self,
        http_client: httpx.Client | None = None,
        weather_service: OpenMeteoService | None = None,
        zip_url: str | None = None,
        timeout_seconds: float | None = None,
        max_download_retries: int = 3,
        retry_delay_seconds: float = 1.5,
    ) -> None:
        settings = get_settings()
        self._external_client = http_client
        self._weather_service = weather_service
        self._zip_url = zip_url or settings.MINSA_ZIP_URL
        self._timeout_seconds = timeout_seconds or settings.MINSA_HTTP_TIMEOUT_SECONDS
        self._max_download_retries = max(1, int(max_download_retries))
        self._retry_delay_seconds = max(0.0, float(retry_delay_seconds))

    @staticmethod
    def _build_remote_signature(headers: dict[str, str]) -> str | None:
        """Construye firma ligera ETag/Last-Modified/Content-Length desde cabeceras HTTP."""
        etag = (headers.get("etag") or "").strip().strip('"')
        last_mod = (headers.get("last_modified") or "").strip()
        content_len = (headers.get("content_length") or "").strip()
        if not etag and not last_mod:
            return None
        return f"ETag={etag}|LM={last_mod}|Bytes={content_len}"

    def _consultar_cabecera_remota(self) -> tuple[str | None, dict[str, str]]:
        """
        Realiza una consulta ligera HEAD al servidor MINSA para detectar en <1 s
        si el archivo oficial cambió sin descargar los ~170 MB completos.
        """
        own_client = self._external_client is None
        client = (
            self._external_client
            if self._external_client is not None
            else httpx.Client(
                timeout=httpx.Timeout(20.0, connect=10.0),
                follow_redirects=True,
                headers={"User-Agent": DEFAULT_USER_AGENT},
            )
        )
        try:
            for intento in range(1, 3):
                try:
                    response = client.head(
                        self._zip_url, headers={"User-Agent": DEFAULT_USER_AGENT}
                    )
                    if response.status_code >= 400:
                        return None, {}
                    headers_info = {
                        "content_type": response.headers.get("content-type", ""),
                        "content_disposition": response.headers.get(
                            "content-disposition", ""
                        ),
                        "last_modified": response.headers.get("last-modified", ""),
                        "etag": response.headers.get("etag", ""),
                        "content_length": response.headers.get("content-length", ""),
                    }
                    return self._build_remote_signature(headers_info), headers_info
                except TRANSIENT_HTTP_ERRORS as exc:
                    if intento < 2:
                        time.sleep(self._retry_delay_seconds)
                        continue
                    logger.warning(
                        "Pre-verificación HEAD en MINSA no disponible tras 2 intentos: %s",
                        exc,
                    )
                    return None, {}
                except Exception as exc:
                    logger.warning("Pre-verificación HEAD en MINSA no disponible: %s", exc)
                    return None, {}
            return None, {}
        finally:
            if own_client:
                client.close()

    def _descargar_streaming_a_disco(
        self,
        dest_path: Path,
    ) -> tuple[str, int, dict[str, str]]:
        """Descarga por streaming a disco temporal calculando SHA-256 al vuelo."""
        own_client = self._external_client is None
        client = (
            self._external_client
            if self._external_client is not None
            else httpx.Client(
                timeout=httpx.Timeout(self._timeout_seconds, connect=30.0),
                follow_redirects=True,
                headers={"User-Agent": DEFAULT_USER_AGENT},
            )
        )

        last_net_exc: Exception | None = None
        try:
            for intento in range(1, self._max_download_retries + 1):
                hasher = hashlib.sha256()
                total_bytes = 0
                headers_info: dict[str, str] = {}
                try:
                    with client.stream(
                        "GET",
                        self._zip_url,
                        headers={"User-Agent": DEFAULT_USER_AGENT},
                    ) as response:
                        if response.status_code >= 400:
                            raise RuntimeError(
                                f"El servidor MINSA respondió HTTP {response.status_code}."
                            )
                        headers_info = {
                            "content_type": response.headers.get("content-type", ""),
                            "content_disposition": response.headers.get(
                                "content-disposition", ""
                            ),
                            "last_modified": response.headers.get("last-modified", ""),
                            "etag": response.headers.get("etag", ""),
                            "content_length": response.headers.get("content-length", ""),
                        }
                        with open(dest_path, "wb") as fh:
                            for chunk in response.iter_bytes(chunk_size=STREAM_CHUNK_BYTES):
                                if chunk:
                                    fh.write(chunk)
                                    hasher.update(chunk)
                                    total_bytes += len(chunk)
                    if total_bytes == 0:
                        raise RuntimeError(
                            "El archivo descargado desde MINSA está vacío (0 bytes)."
                        )
                    return hasher.hexdigest(), total_bytes, headers_info
                except TRANSIENT_HTTP_ERRORS as exc:
                    last_net_exc = exc
                    if dest_path.exists():
                        dest_path.unlink(missing_ok=True)
                    logger.warning(
                        "Intento %s/%s interrumpido al descargar desde MINSA REUNIS: %s",
                        intento,
                        self._max_download_retries,
                        exc,
                    )
                    if intento < self._max_download_retries:
                        time.sleep(self._retry_delay_seconds * intento)
                        continue
            logger.error("Agotados los reintentos contra MINSA REUNIS: %s", last_net_exc)
            raise RuntimeError(
                "El servidor externo de MINSA REUNIS no respondió o la conexión se "
                "interrumpió temporalmente. Verifique su conexión a internet e intente "
                "nuevamente en unos minutos."
            ) from last_net_exc
        finally:
            if own_client:
                client.close()

    @staticmethod
    def _resolver_ruta_modelo(
        archive_path: Path,
        temp_dir: Path,
    ) -> tuple[Path, dict[str, Any]]:
        """
        Inspecciona la estructura ZIP/OOXML descargada y resuelve el archivo que contiene
        el modelo tabular VertiPaq (ya sea directo en xl/model/item.data o empaquetado).
        """
        if not zipfile.is_zipfile(archive_path):
            raise RuntimeError(
                "El recurso descargado desde MINSA no corresponde a un archivo ZIP/OOXML válido."
            )

        with zipfile.ZipFile(archive_path, "r") as zf:
            infos = zf.infolist()
            names = [info.filename for info in infos]
            size_by_name = {info.filename: info.file_size for info in infos}

            if "xl/model/item.data" in size_by_name or "DataModel" in size_by_name:
                model_entry = (
                    "xl/model/item.data"
                    if "xl/model/item.data" in size_by_name
                    else "DataModel"
                )
                return archive_path, {
                    "formato_detectado": "XLSX_POWER_PIVOT_VERTIPAQ",
                    "entradas_zip": len(names),
                    "entrada_modelo": model_entry,
                    "tamano_modelo_bytes": int(size_by_name[model_entry]),
                }

            candidatos = [
                n for n in names if n.lower().endswith((".xlsx", ".pbix"))
            ]
            if not candidatos:
                raise RuntimeError(
                    "No se encontró modelo tabular VertiPaq ni libro .xlsx/.pbix dentro del ZIP de MINSA."
                )

            target_member = candidatos[0]
            extracted_path = temp_dir / Path(target_member).name
            with zf.open(target_member, "r") as src, open(extracted_path, "wb") as dst:
                shutil.copyfileobj(src, dst, length=STREAM_CHUNK_BYTES)

        with zipfile.ZipFile(extracted_path, "r") as inner_zf:
            inner_names = inner_zf.namelist()
            inner_sizes = {info.filename: info.file_size for info in inner_zf.infolist()}
            model_entry = (
                "xl/model/item.data"
                if "xl/model/item.data" in inner_sizes
                else "DataModel"
            )
            return extracted_path, {
                "formato_detectado": "ZIP_CON_XLSX_POWER_PIVOT",
                "archivo_interno": target_member,
                "entradas_zip": len(inner_names),
                "entrada_modelo": model_entry,
                "tamano_modelo_bytes": int(inner_sizes.get(model_entry, 0)),
            }

    def _extraer_cubo_vertipaq(
        self,
        archive_path: Path,
        temp_dir: Path,
    ) -> MinsaCubeExtraction:
        """
        Lee las tablas de dimensiones y recorre EMERGENCIAS por bloques con on_disk=True
        aplicando los filtros exactos de la tesis (J45/J46 + RESIDENCIA CHICLAYO + EMERGENCIA).
        """
        model_path, estructura = self._resolver_ruta_modelo(archive_path, temp_dir)

        with PBIXRay(str(model_path), on_disk=True, temp_dir=str(temp_dir)) as model:
            tablas = [str(t) for t in model.tables]
            estructura["tablas_modelo"] = tablas
            requeridas = {"EMERGENCIAS", "CIEX", "RESIDENCIA", "UPS"}
            faltantes = requeridas - set(tablas)
            if faltantes:
                raise RuntimeError(
                    f"El cubo MINSA no contiene las tablas requeridas: {sorted(faltantes)}"
                )

            ciex_df = model.get_table("CIEX")
            valid_codigos = sorted(
                set(
                    ciex_df.loc[
                        ciex_df["cod_cat"]
                        .astype(str)
                        .str.strip()
                        .str.upper()
                        .isin({"J45", "J46"}),
                        "codigo",
                    ]
                    .astype(str)
                    .str.strip()
                )
            )
            if not valid_codigos:
                raise RuntimeError(
                    "No se encontraron códigos J45/J46 en la dimensión CIEX del cubo MINSA."
                )

            res_df = model.get_table("RESIDENCIA")
            valid_ubigeos = set(
                res_df.loc[
                    res_df["prov"].astype(str).str.strip().str.upper() == "CHICLAYO",
                    "ubi_inei",
                ]
                .astype(str)
                .str.strip()
            )
            if not valid_ubigeos:
                raise RuntimeError(
                    "No se encontraron ubigeos de provincia CHICLAYO en RESIDENCIA."
                )

            ups_df = model.get_table("UPS")
            valid_ups = set(
                ups_df.loc[
                    ups_df["desups"].astype(str).str.strip().str.upper() == "EMERGENCIA",
                    "codups",
                ]
                .astype(str)
                .str.strip()
            )
            if not valid_ups:
                raise RuntimeError(
                    "No se encontraron códigos de UPS == 'EMERGENCIA' en la dimensión UPS."
                )

            codigos_set = set(valid_codigos)
            filas_totales = 0
            min_fec: pd.Timestamp | None = None
            max_fec: pd.Timestamp | None = None
            conteos_diarios: dict[date, int] = {}

            for chunk in model.iter_table(
                "EMERGENCIAS",
                columns=["fecate", "codigo", "ubigeo", "ups", "casos"],
                chunk_size=VERTIPAQ_CHUNK_ROWS,
                strings_as_categorical=True,
            ):
                filas_totales += int(len(chunk))
                fec_col = pd.to_datetime(chunk["fecate"], errors="coerce")
                c_min = fec_col.min()
                c_max = fec_col.max()
                if pd.notna(c_min):
                    min_fec = c_min if min_fec is None or c_min < min_fec else min_fec
                if pd.notna(c_max):
                    max_fec = c_max if max_fec is None or c_max > max_fec else max_fec

                cod_s = chunk["codigo"].astype(str).str.strip()
                ubi_s = chunk["ubigeo"].astype(str).str.strip()
                ups_s = chunk["ups"].astype(str).str.strip()

                mask = (
                    cod_s.isin(codigos_set)
                    & ubi_s.isin(valid_ubigeos)
                    & ups_s.isin(valid_ups)
                    & fec_col.notna()
                )
                if mask.any():
                    sub = pd.DataFrame(
                        {
                            "fecate": fec_col.loc[mask],
                            "casos": pd.to_numeric(
                                chunk.loc[mask, "casos"], errors="coerce"
                            ).fillna(0),
                        }
                    )
                    grp = sub.groupby("fecate", observed=True)["casos"].sum()
                    for dt_val, total_casos in grp.items():
                        d_key = pd.Timestamp(dt_val).date()
                        conteos_diarios[d_key] = conteos_diarios.get(d_key, 0) + int(
                            round(float(total_casos))
                        )

        if min_fec is None or max_fec is None:
            raise RuntimeError(
                "No se pudo determinar el rango de fechas publicado en EMERGENCIAS."
            )

        return MinsaCubeExtraction(
            fecha_min_publicada=pd.Timestamp(min_fec).date(),
            fecha_max_publicada=pd.Timestamp(max_fec).date(),
            filas_totales_cubo=filas_totales,
            codigos_cie_filtrados=valid_codigos,
            ubigeos_chiclayo_count=len(valid_ubigeos),
            ups_emergencia_count=len(valid_ups),
            conteos_diarios_asma=conteos_diarios,
            estructura_archivo=estructura,
        )

    @staticmethod
    def reconciliar_contra_semilla(
        conteos_minsa: dict[date, int],
        seed_df: pd.DataFrame | None = None,
    ) -> dict[str, Any]:
        """
        Compara los conteos diarios extraídos del cubo MINSA contra el archivo semilla
        BD 2017-2026.xlsx (2017-01-01 a 2026-08-31) y reporta exactitud y diferencias.
        """
        df = seed_df.copy() if seed_df is not None else load_seed_dataframe()
        df["fecha_dt"] = pd.to_datetime(df["fecha"]).dt.date
        df["asma_semilla"] = df["Asma"].astype(int)
        df["asma_minsa"] = [int(conteos_minsa.get(d, 0)) for d in df["fecha_dt"]]
        df["diferencia"] = df["asma_minsa"] - df["asma_semilla"]
        df["anio"] = pd.to_datetime(df["fecha"]).dt.year

        total_dias = int(len(df))
        exactos = int((df["diferencia"] == 0).sum())
        pct = round((100.0 * exactos / total_dias), 4) if total_dias > 0 else 0.0

        def _resumen_sub(sub: pd.DataFrame) -> dict[str, Any]:
            n = int(len(sub))
            ex = int((sub["diferencia"] == 0).sum())
            return {
                "dias": n,
                "dias_exactos": ex,
                "total_casos_semilla": int(sub["asma_semilla"].sum()),
                "total_casos_minsa": int(sub["asma_minsa"].sum()),
            }

        diffs = df[df["diferencia"] != 0]
        diferencias_puntuales = [
            {
                "fecha": r["fecha_dt"].isoformat(),
                "asma_semilla": int(r["asma_semilla"]),
                "asma_minsa": int(r["asma_minsa"]),
                "diferencia": int(r["diferencia"]),
            }
            for _, r in diffs.head(30).iterrows()
        ]

        return {
            "dias_evaluados": total_dias,
            "dias_coincidentes_exactos": exactos,
            "porcentaje_coincidencia_exacta": pct,
            "resumen_2025": _resumen_sub(df[df["anio"] == 2025]),
            "resumen_2026_ene_ago": _resumen_sub(df[df["anio"] == 2026]),
            "diferencias_puntuales": diferencias_puntuales,
        }

    def sync_minsa(
        self,
        db: Session,
        force: bool = False,
        protect_seed: bool = True,
    ) -> dict[str, Any]:
        """
        Descarga el archivo oficial MINSA por streaming a una carpeta temporal, valida
        cambios mediante SHA-256, extrae conteos de asma en emergencia para Chiclayo,
        sincroniza clima faltante si aplica y persiste daily_records + etl_sync_logs.
        """
        temp_dir = Path(tempfile.mkdtemp(prefix="minsa_etl_"))
        sha256_hex: str | None = None
        try:
            last_ok: EtlSyncLog | None = None
            last_skip: EtlSyncLog | None = None
            has_minsa_rows = False
            if not force:
                last_ok = db.scalar(
                    select(EtlSyncLog)
                    .where(
                        EtlSyncLog.tipo == TipoEtl.MINSA_ZIP,
                        EtlSyncLog.estado == "COMPLETADO",
                    )
                    .order_by(EtlSyncLog.id.desc())
                    .limit(1)
                )
                last_skip = db.scalar(
                    select(EtlSyncLog)
                    .where(
                        EtlSyncLog.tipo == TipoEtl.MINSA_ZIP,
                        EtlSyncLog.estado == "OMITIDO_SIN_CAMBIOS",
                    )
                    .order_by(EtlSyncLog.id.desc())
                    .limit(1)
                )
                has_minsa_rows = (
                    int(
                        db.scalar(
                            select(func.count())
                            .select_from(DailyRecord)
                            .where(DailyRecord.fuente_asma == FuenteAsma.MINSA_OFICIAL)
                        )
                        or 0
                    )
                    > 0
                )

                if last_ok is not None and has_minsa_rows:
                    remote_sig, head_headers = self._consultar_cabecera_remota()
                    if remote_sig:
                        marker = f"[HEAD:{remote_sig}]"
                        ok_matches = marker in (last_ok.detalle or "")
                        skip_matches = (
                            last_skip is not None
                            and last_skip.sha256 == last_ok.sha256
                            and marker in (last_skip.detalle or "")
                        )
                        if ok_matches or skip_matches:
                            msg = (
                                "Datos oficiales MINSA sin cambios publicados desde el "
                                f"último corte. {marker}"
                            )
                            skip_log = EtlSyncLog(
                                tipo=TipoEtl.MINSA_ZIP,
                                estado="OMITIDO_SIN_CAMBIOS",
                                sha256=last_ok.sha256,
                                filas_procesadas=0,
                                detalle=msg,
                            )
                            db.add(skip_log)
                            db.commit()
                            db.refresh(skip_log)
                            logger.info(msg)
                            return {
                                "estado": "OMITIDO_SIN_CAMBIOS",
                                "omitido_por_hash": True,
                                "etl_log_id": skip_log.id,
                                "sha256": last_ok.sha256,
                                "bytes_descargados": 0,
                                "fecha_min_publicada_minsa": None,
                                "fecha_max_publicada_minsa": None,
                                "filas_totales_cubo": None,
                                "dias_actualizados_minsa": 0,
                                "dias_con_cero_explicito": 0,
                                "sobrescritos_manual_geresa": 0,
                                "dias_protegidos_seed": 0,
                                "clima_sincronizado_automaticamente": False,
                                "estructura_archivo": head_headers,
                                "reconciliacion_tesis": None,
                                "mensaje": msg,
                            }

            payload_path = temp_dir / "minsa_payload.bin"
            sha256_hex, bytes_descargados, headers_info = (
                self._descargar_streaming_a_disco(payload_path)
            )
            get_sig = self._build_remote_signature(headers_info)
            head_tag = f" [HEAD:{get_sig}]" if get_sig else ""

            if not force:
                if (
                    last_ok is not None
                    and last_ok.sha256 == sha256_hex
                    and has_minsa_rows
                ):
                    msg = (
                        f"Archivo MINSA sin cambios (SHA-256={sha256_hex[:12]}...); "
                        f"se omite reproceso para ahorrar cómputo en Kiri.{head_tag}"
                    )
                    skip_log = EtlSyncLog(
                        tipo=TipoEtl.MINSA_ZIP,
                        estado="OMITIDO_SIN_CAMBIOS",
                        sha256=sha256_hex,
                        filas_procesadas=0,
                        detalle=msg,
                    )
                    db.add(skip_log)
                    db.commit()
                    db.refresh(skip_log)
                    logger.info(msg)
                    return {
                        "estado": "OMITIDO_SIN_CAMBIOS",
                        "omitido_por_hash": True,
                        "etl_log_id": skip_log.id,
                        "sha256": sha256_hex,
                        "bytes_descargados": bytes_descargados,
                        "fecha_min_publicada_minsa": None,
                        "fecha_max_publicada_minsa": None,
                        "filas_totales_cubo": None,
                        "dias_actualizados_minsa": 0,
                        "dias_con_cero_explicito": 0,
                        "sobrescritos_manual_geresa": 0,
                        "dias_protegidos_seed": 0,
                        "clima_sincronizado_automaticamente": False,
                        "estructura_archivo": headers_info,
                        "reconciliacion_tesis": None,
                        "mensaje": msg,
                    }

            extraction = self._extraer_cubo_vertipaq(
                archive_path=payload_path, temp_dir=temp_dir
            )
            extraction.estructura_archivo.update(headers_info)
            extraction.estructura_archivo["codigos_cie_filtrados"] = (
                extraction.codigos_cie_filtrados
            )
            extraction.estructura_archivo["ubigeos_chiclayo_count"] = (
                extraction.ubigeos_chiclayo_count
            )
            extraction.estructura_archivo["ups_emergencia_count"] = (
                extraction.ups_emergencia_count
            )

            reconciliacion = self.reconciliar_contra_semilla(
                extraction.conteos_diarios_asma
            )

            fecha_ini = (
                LIVE_MINSA_START_DATE if protect_seed else extraction.fecha_min_publicada
            )
            fecha_fin = extraction.fecha_max_publicada
            clima_sincronizado_auto = False
            dias_actualizados = 0
            dias_cero = 0
            sobrescritos_manual = 0
            dias_protegidos_seed = 0

            if protect_seed:
                dias_protegidos_seed = int(
                    db.scalar(
                        select(func.count())
                        .select_from(DailyRecord)
                        .where(DailyRecord.fuente_asma == FuenteAsma.SEED_TESIS)
                    )
                    or 0
                )

            if fecha_fin >= fecha_ini:
                total_dias_rango = (fecha_fin - fecha_ini).days + 1
                fechas_objetivo = [
                    fecha_ini + timedelta(days=k) for k in range(total_dias_rango)
                ]

                existing_dates = set(
                    db.scalars(
                        select(DailyRecord.fecha).where(
                            DailyRecord.fecha >= fecha_ini,
                            DailyRecord.fecha <= fecha_fin,
                        )
                    ).all()
                )
                missing_weather = [d for d in fechas_objetivo if d not in existing_dates]
                if missing_weather:
                    weather_svc = self._weather_service or OpenMeteoService()
                    weather_svc.sync_weather(db=db, start_date=min(missing_weather))
                    clima_sincronizado_auto = True

                records = db.scalars(
                    select(DailyRecord).where(
                        DailyRecord.fecha >= fecha_ini,
                        DailyRecord.fecha <= fecha_fin,
                    )
                ).all()
                by_date = {rec.fecha: rec for rec in records}

                faltantes_tras_clima = [d for d in fechas_objetivo if d not in by_date]
                if faltantes_tras_clima:
                    raise RuntimeError(
                        f"Faltan registros climáticos base para fechas MINSA: {faltantes_tras_clima[:5]}"
                    )

                for d in fechas_objetivo:
                    rec = by_date[d]
                    if protect_seed and rec.fuente_asma == FuenteAsma.SEED_TESIS:
                        continue

                    casos_dia = int(extraction.conteos_diarios_asma.get(d, 0))
                    if rec.fuente_asma == FuenteAsma.MANUAL_GERESA:
                        sobrescritos_manual += 1
                    if casos_dia == 0:
                        dias_cero += 1

                    # Actualizar exclusivamente conteo de asma y fuente oficial; clima intacto
                    rec.asma = casos_dia
                    rec.fuente_asma = FuenteAsma.MINSA_OFICIAL
                    dias_actualizados += 1

            detalle = (
                f"Sincronización MINSA completada ({fecha_ini.isoformat()} a "
                f"{fecha_fin.isoformat()}): {dias_actualizados} días actualizados "
                f"({dias_cero} con 0 casos explícito, {sobrescritos_manual} sobrescritos "
                f"desde MANUAL_GERESA, {dias_protegidos_seed} protegidos SEED_TESIS). "
                f"Reconciliación semilla: {reconciliacion['dias_coincidentes_exactos']}/"
                f"{reconciliacion['dias_evaluados']} días exactos "
                f"({reconciliacion['porcentaje_coincidencia_exacta']}%).{head_tag}"
            )
            etl_log = EtlSyncLog(
                tipo=TipoEtl.MINSA_ZIP,
                estado="COMPLETADO",
                sha256=sha256_hex,
                filas_procesadas=dias_actualizados,
                detalle=detalle,
            )
            db.add(etl_log)
            db.commit()
            db.refresh(etl_log)
            logger.info(detalle)

            return {
                "estado": "COMPLETADO",
                "omitido_por_hash": False,
                "etl_log_id": etl_log.id,
                "sha256": sha256_hex,
                "bytes_descargados": bytes_descargados,
                "fecha_min_publicada_minsa": extraction.fecha_min_publicada,
                "fecha_max_publicada_minsa": extraction.fecha_max_publicada,
                "filas_totales_cubo": extraction.filas_totales_cubo,
                "dias_actualizados_minsa": dias_actualizados,
                "dias_con_cero_explicito": dias_cero,
                "sobrescritos_manual_geresa": sobrescritos_manual,
                "dias_protegidos_seed": dias_protegidos_seed,
                "clima_sincronizado_automaticamente": clima_sincronizado_auto,
                "estructura_archivo": extraction.estructura_archivo,
                "reconciliacion_tesis": reconciliacion,
                "mensaje": detalle,
            }
        except Exception as exc:
            db.rollback()
            err_msg = f"Error en sincronización MINSA: {exc}"
            logger.exception(err_msg)
            err_log = EtlSyncLog(
                tipo=TipoEtl.MINSA_ZIP,
                estado="ERROR",
                sha256=sha256_hex,
                filas_procesadas=0,
                detalle=err_msg[:2000],
            )
            db.add(err_log)
            db.commit()
            raise
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
