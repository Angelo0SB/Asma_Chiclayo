from datetime import date, datetime, timedelta
import hashlib
import json
import logging
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DailyRecord, EtlSyncLog, FuenteAsma, FuenteClima, TipoEtl
from app.ml.feature_engineering import calcular_humedad_especifica_gkg

logger = logging.getLogger(__name__)

CHICLAYO_LAT = -6.7714
CHICLAYO_LON = -79.8409
CHICLAYO_TZ = "America/Lima"
FALLBACK_PRESSURE_HPA = 1013.25

ARCHIVE_WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

SEED_FALLBACK_START_DATE = date(2026, 9, 1)


def _hourly_json_to_dataframe(payload: dict[str, Any], columns: list[str]) -> pd.DataFrame:
    """Convierte el bloque 'hourly' de Open-Meteo en un DataFrame indexado por timestamp."""
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        return pd.DataFrame(columns=columns, dtype=float)

    data: dict[str, Any] = {}
    for col in columns:
        raw_vals = hourly.get(col)
        if raw_vals is None:
            data[col] = np.nan
        else:
            data[col] = pd.to_numeric(pd.Series(raw_vals), errors="coerce").to_numpy()

    df = pd.DataFrame(data, index=pd.to_datetime(times))
    df.index.name = "time"
    return df


def _imputar_cola_diurna(series: pd.Series) -> pd.Series:
    """
    Imputa valores nulos residuales (p. ej. cola de pronóstico CAMS > 120 h) usando el
    perfil diurno promedio por hora del día (0..23) de las últimas 72 horas válidas,
    con respaldo ffill/bfill y truncamiento no negativo.
    """
    s = pd.to_numeric(series, errors="coerce").copy()
    if s.isna().any():
        valid = s.dropna()
        if not valid.empty:
            recent_valid = valid.tail(72)
            diurnal_profile = recent_valid.groupby(recent_valid.index.hour).mean()
            missing_mask = s.isna()
            mapped_vals = s.index[missing_mask].hour.map(diurnal_profile)
            s.loc[missing_mask] = pd.Series(
                mapped_vals, index=s.index[missing_mask]
            ).to_numpy(dtype=float)
        s = s.ffill().bfill().fillna(0.0)
    return s.clip(lower=0.0)


class OpenMeteoService:
    """
    Conector oficial de meteorología y calidad del aire en vivo para Chiclayo
    (lat=-6.7714, lon=-79.8409, timezone=America/Lima) mediante Open-Meteo.
    """

    def __init__(
        self,
        http_client: httpx.Client | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._external_client = http_client
        self._timeout_seconds = timeout_seconds

    def _get_json(self, client: httpx.Client, url: str, params: dict[str, Any]) -> dict[str, Any]:
        resp = client.get(url, params=params)
        if resp.status_code >= 400:
            detail = resp.text[:400]
            raise RuntimeError(
                f"Open-Meteo respondió HTTP {resp.status_code} en {url}: {detail}"
            )
        payload = resp.json()
        if isinstance(payload, dict) and payload.get("error"):
            raise RuntimeError(
                f"Error reportado por Open-Meteo en {url}: {payload.get('reason', payload)}"
            )
        return payload

    def _resolve_sync_window(
        self,
        db: Session,
        today: date,
        start_date: date | None,
        forecast_days_ahead: int,
    ) -> tuple[date, date]:
        target_end = today + timedelta(days=forecast_days_ahead)
        if start_date is not None:
            resolved_start = start_date
        else:
            max_consolidated = db.scalar(
                select(func.max(DailyRecord.fecha)).where(
                    DailyRecord.fuente_clima.in_(
                        [FuenteClima.MERRA2_SEED, FuenteClima.OPEN_METEO_ARCHIVE]
                    )
                )
            )
            if max_consolidated is not None:
                resolved_start = max_consolidated + timedelta(days=1)
            else:
                resolved_start = SEED_FALLBACK_START_DATE

        if resolved_start > target_end:
            resolved_start = today
        return resolved_start, target_end

    def _fetch_hourly_merged(
        self,
        resolved_start: date,
        target_end: date,
        today: date,
    ) -> tuple[pd.DataFrame, set[date]]:
        weather_cols = ["temperature_2m", "relative_humidity_2m", "surface_pressure"]
        aq_cols = ["pm2_5", "sulphur_dioxide"]

        full_index = pd.date_range(
            start=datetime.combine(resolved_start, datetime.min.time()),
            end=datetime.combine(target_end, datetime.min.time()) + timedelta(hours=23),
            freq="h",
        )
        full_index.name = "time"

        own_client = self._external_client is None
        client = (
            self._external_client
            if self._external_client is not None
            else httpx.Client(timeout=self._timeout_seconds)
        )

        try:
            # 1. Meteorología histórica (archive) y reciente/futura (forecast)
            df_w_arch = pd.DataFrame(columns=weather_cols, dtype=float)
            archive_complete_dates: set[date] = set()
            archive_limit = today - timedelta(days=2)
            called_archive_weather = False

            if resolved_start <= archive_limit:
                arch_end = min(target_end, archive_limit)
                called_archive_weather = True
                w_arch_json = self._get_json(
                    client,
                    ARCHIVE_WEATHER_URL,
                    {
                        "latitude": CHICLAYO_LAT,
                        "longitude": CHICLAYO_LON,
                        "start_date": resolved_start.isoformat(),
                        "end_date": arch_end.isoformat(),
                        "hourly": ",".join(weather_cols),
                        "timezone": CHICLAYO_TZ,
                    },
                )
                df_w_arch = _hourly_json_to_dataframe(w_arch_json, weather_cols)
                if not df_w_arch.empty:
                    valid_mask = (
                        df_w_arch["temperature_2m"].notna()
                        & df_w_arch["relative_humidity_2m"].notna()
                    )
                    counts_by_day = (
                        valid_mask.groupby(df_w_arch.index.date).sum().to_dict()
                    )
                    archive_complete_dates = {
                        d
                        for d, cnt in counts_by_day.items()
                        if d < today and int(cnt) == 24
                    }

            df_w_fc = pd.DataFrame(columns=weather_cols, dtype=float)
            if target_end >= today - timedelta(days=7):
                days_back = (today - resolved_start).days + 1
                if called_archive_weather:
                    past_days = 7
                else:
                    past_days = min(92, max(7, days_back))
                forecast_days = min(16, max(1, (target_end - today).days + 1))
                w_fc_json = self._get_json(
                    client,
                    FORECAST_WEATHER_URL,
                    {
                        "latitude": CHICLAYO_LAT,
                        "longitude": CHICLAYO_LON,
                        "hourly": ",".join(weather_cols),
                        "past_days": past_days,
                        "forecast_days": forecast_days,
                        "timezone": CHICLAYO_TZ,
                    },
                )
                df_w_fc = _hourly_json_to_dataframe(w_fc_json, weather_cols)

            df_w = df_w_arch.reindex(full_index)
            if not df_w_fc.empty:
                df_w = df_w.combine_first(df_w_fc.reindex(full_index))
            df_w = df_w.reindex(full_index)

            # 2. Calidad del aire (histórico hasta hoy - 1 y reciente/futuro vía past_days/forecast_days)
            df_aq_hist = pd.DataFrame(columns=aq_cols, dtype=float)
            aq_hist_limit = today - timedelta(days=1)
            if resolved_start <= today - timedelta(days=2):
                aq_end = min(target_end, aq_hist_limit)
                aq_hist_json = self._get_json(
                    client,
                    AIR_QUALITY_URL,
                    {
                        "latitude": CHICLAYO_LAT,
                        "longitude": CHICLAYO_LON,
                        "start_date": resolved_start.isoformat(),
                        "end_date": aq_end.isoformat(),
                        "hourly": ",".join(aq_cols),
                        "timezone": CHICLAYO_TZ,
                    },
                )
                df_aq_hist = _hourly_json_to_dataframe(aq_hist_json, aq_cols)

            df_aq_fc = pd.DataFrame(columns=aq_cols, dtype=float)
            if target_end >= today - timedelta(days=6):
                aq_fc_json = self._get_json(
                    client,
                    AIR_QUALITY_URL,
                    {
                        "latitude": CHICLAYO_LAT,
                        "longitude": CHICLAYO_LON,
                        "hourly": ",".join(aq_cols),
                        "past_days": 7,
                        "forecast_days": 7,
                        "timezone": CHICLAYO_TZ,
                    },
                )
                df_aq_fc = _hourly_json_to_dataframe(aq_fc_json, aq_cols)

            df_aq = df_aq_hist.reindex(full_index)
            if not df_aq_fc.empty:
                df_aq = df_aq.combine_first(df_aq_fc.reindex(full_index))
            df_aq = df_aq.reindex(full_index)
        finally:
            if own_client:
                client.close()

        # Combinar y verificar cobertura horaria sin huecos
        merged = pd.concat([df_w, df_aq], axis=1)
        merged["surface_pressure"] = pd.to_numeric(
            merged["surface_pressure"], errors="coerce"
        ).fillna(FALLBACK_PRESSURE_HPA)

        for col in ("temperature_2m", "relative_humidity_2m"):
            merged[col] = pd.to_numeric(merged[col], errors="coerce").astype(float)
            if merged[col].isna().any():
                merged[col] = merged[col].interpolate(method="time").ffill().bfill()
            if merged[col].isna().any():
                raise RuntimeError(
                    f"No se pudieron completar los datos horarios de '{col}' en Open-Meteo."
                )

        merged["relative_humidity_2m"] = merged["relative_humidity_2m"].clip(
            lower=1.0, upper=100.0
        )

        # Imputación diurna de cola para horas faltantes de CAMS (> 120 h)
        for col in aq_cols:
            merged[col] = _imputar_cola_diurna(merged[col])

        return merged, archive_complete_dates

    @staticmethod
    def _agregar_diario_psicrometrico(
        merged_hourly: pd.DataFrame,
        archive_complete_dates: set[date],
        today: date,
    ) -> pd.DataFrame:
        """
        Convierte cada registro horario a humedad específica (g/kg) y agrega a diario
        calculando mean/max/min y DTR = Temp_max - Temp_min.
        """
        df = merged_hourly.copy()
        df["humedad_especifica_gkg"] = calcular_humedad_especifica_gkg(
            df["temperature_2m"],
            df["relative_humidity_2m"],
            df["surface_pressure"],
        )
        df["fecha"] = df.index.date

        grouped = (
            df.groupby("fecha", sort=True)
            .agg(
                horas=("temperature_2m", "count"),
                pm25_mean=("pm2_5", "mean"),
                pm25_max=("pm2_5", "max"),
                pm25_min=("pm2_5", "min"),
                so2_mean=("sulphur_dioxide", "mean"),
                so2_max=("sulphur_dioxide", "max"),
                so2_min=("sulphur_dioxide", "min"),
                temp_mean=("temperature_2m", "mean"),
                temp_max=("temperature_2m", "max"),
                temp_min=("temperature_2m", "min"),
                humedad_mean=("humedad_especifica_gkg", "mean"),
                humedad_max=("humedad_especifica_gkg", "max"),
                humedad_min=("humedad_especifica_gkg", "min"),
            )
            .reset_index()
        )
        incomplete = grouped[grouped["horas"] != 24]
        if not incomplete.empty:
            raise RuntimeError(
                f"Se detectaron días con cobertura horaria incompleta (<24h): "
                f"{incomplete['fecha'].astype(str).tolist()}"
            )

        grouped["dtr"] = grouped["temp_max"] - grouped["temp_min"]
        grouped["fuente_clima"] = grouped["fecha"].apply(
            lambda f: (
                FuenteClima.OPEN_METEO_ARCHIVE
                if (f < today and f in archive_complete_dates)
                else FuenteClima.OPEN_METEO_FORECAST
            )
        )
        return grouped

    def sync_weather(
        self,
        db: Session,
        start_date: date | None = None,
        forecast_days_ahead: int = 7,
    ) -> dict[str, Any]:
        """
        Sincroniza variables climáticas y de calidad del aire desde Open-Meteo hasta
        hoy + forecast_days_ahead, realizando UPSERT seguro en daily_records y auditando
        la ejecución en etl_sync_logs.
        """
        today = datetime.now(ZoneInfo(CHICLAYO_TZ)).date()
        resolved_start, target_end = self._resolve_sync_window(
            db=db,
            today=today,
            start_date=start_date,
            forecast_days_ahead=forecast_days_ahead,
        )

        try:
            merged_hourly, archive_complete_dates = self._fetch_hourly_merged(
                resolved_start=resolved_start,
                target_end=target_end,
                today=today,
            )
            daily_df = self._agregar_diario_psicrometrico(
                merged_hourly=merged_hourly,
                archive_complete_dates=archive_complete_dates,
                today=today,
            )

            existing_rows = db.scalars(
                select(DailyRecord).where(
                    DailyRecord.fecha >= resolved_start,
                    DailyRecord.fecha <= target_end,
                )
            ).all()
            existing_by_date = {row.fecha: row for row in existing_rows}

            insertados = 0
            actualizados = 0
            protegidos_seed = 0
            dias_archivo = 0
            dias_pronostico = 0
            hash_payload: list[dict[str, Any]] = []

            for rec in daily_df.to_dict("records"):
                fecha_rec: date = rec["fecha"]
                fuente_clima: FuenteClima = rec["fuente_clima"]
                existing = existing_by_date.get(fecha_rec)

                if existing is not None and existing.fuente_clima == FuenteClima.MERRA2_SEED:
                    protegidos_seed += 1
                    continue

                if fuente_clima == FuenteClima.OPEN_METEO_ARCHIVE:
                    dias_archivo += 1
                else:
                    dias_pronostico += 1

                if existing is not None:
                    existing.pm25_mean = float(rec["pm25_mean"])
                    existing.pm25_max = float(rec["pm25_max"])
                    existing.pm25_min = float(rec["pm25_min"])
                    existing.so2_mean = float(rec["so2_mean"])
                    existing.so2_max = float(rec["so2_max"])
                    existing.so2_min = float(rec["so2_min"])
                    existing.temp_mean = float(rec["temp_mean"])
                    existing.temp_max = float(rec["temp_max"])
                    existing.temp_min = float(rec["temp_min"])
                    existing.dtr = float(rec["dtr"])
                    existing.humedad_mean = float(rec["humedad_mean"])
                    existing.humedad_max = float(rec["humedad_max"])
                    existing.humedad_min = float(rec["humedad_min"])
                    existing.fuente_clima = fuente_clima
                    actualizados += 1
                else:
                    db.add(
                        DailyRecord(
                            fecha=fecha_rec,
                            asma=None,
                            fuente_asma=FuenteAsma.PENDIENTE,
                            pm25_mean=float(rec["pm25_mean"]),
                            pm25_max=float(rec["pm25_max"]),
                            pm25_min=float(rec["pm25_min"]),
                            so2_mean=float(rec["so2_mean"]),
                            so2_max=float(rec["so2_max"]),
                            so2_min=float(rec["so2_min"]),
                            temp_mean=float(rec["temp_mean"]),
                            temp_max=float(rec["temp_max"]),
                            temp_min=float(rec["temp_min"]),
                            dtr=float(rec["dtr"]),
                            humedad_mean=float(rec["humedad_mean"]),
                            humedad_max=float(rec["humedad_max"]),
                            humedad_min=float(rec["humedad_min"]),
                            fuente_clima=fuente_clima,
                        )
                    )
                    insertados += 1

                hash_payload.append(
                    {
                        "fecha": fecha_rec.isoformat(),
                        "pm25_mean": round(float(rec["pm25_mean"]), 4),
                        "so2_mean": round(float(rec["so2_mean"]), 4),
                        "temp_mean": round(float(rec["temp_mean"]), 4),
                        "dtr": round(float(rec["dtr"]), 4),
                        "humedad_mean": round(float(rec["humedad_mean"]), 4),
                        "fuente": fuente_clima.value,
                    }
                )

            digest = hashlib.sha256(
                json.dumps(hash_payload, sort_keys=True).encode("utf-8")
            ).hexdigest()

            total_procesadas = insertados + actualizados
            detalle = (
                f"Sincronización Open-Meteo Chiclayo ({resolved_start.isoformat()} a "
                f"{target_end.isoformat()}): {insertados} insertados, {actualizados} "
                f"actualizados ({dias_archivo} archivo, {dias_pronostico} pronóstico), "
                f"{protegidos_seed} protegidos MERRA2_SEED."
            )
            etl_log = EtlSyncLog(
                tipo=TipoEtl.OPEN_METEO,
                estado="COMPLETADO",
                sha256=digest,
                filas_procesadas=total_procesadas,
                detalle=detalle,
            )
            db.add(etl_log)
            db.commit()
            db.refresh(etl_log)

            hum_min_obs = float(daily_df["humedad_mean"].min())
            hum_max_obs = float(daily_df["humedad_mean"].max())
            logger.info(detalle)

            return {
                "estado": "COMPLETADO",
                "etl_log_id": etl_log.id,
                "sha256": digest,
                "fecha_inicio": resolved_start.isoformat(),
                "fecha_fin": target_end.isoformat(),
                "total_dias_ventana": int(len(daily_df)),
                "insertados": insertados,
                "actualizados": actualizados,
                "protegidos_seed": protegidos_seed,
                "dias_archivo": dias_archivo,
                "dias_pronostico": dias_pronostico,
                "humedad_especifica_gkg_rango": {
                    "min": round(hum_min_obs, 4),
                    "max": round(hum_max_obs, 4),
                },
                "mensaje": detalle,
            }
        except Exception as exc:
            db.rollback()
            err_msg = (
                f"Error en sincronización Open-Meteo ({resolved_start.isoformat()} a "
                f"{target_end.isoformat()}): {exc}"
            )
            logger.exception(err_msg)
            err_log = EtlSyncLog(
                tipo=TipoEtl.OPEN_METEO,
                estado="ERROR",
                sha256=None,
                filas_procesadas=0,
                detalle=err_msg[:2000],
            )
            db.add(err_log)
            db.commit()
            raise
