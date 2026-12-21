import logging
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Engine, func, insert, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import DailyRecord, FuenteAsma, FuenteClima
from app.db.session import engine as default_engine
from app.db.session import init_db

logger = logging.getLogger(__name__)

EXPECTED_EXCEL_COLUMNS: tuple[str, ...] = (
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


def load_seed_dataframe(
    excel_path: Path | None = None,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Lee y valida la semilla oficial BD 2017-2026.xlsx (3,530 filas, 15 columnas)."""
    settings = get_settings()
    target_path = excel_path or settings.excel_seed_path
    target_sheet = sheet_name or settings.EXCEL_SEED_SHEET

    if not target_path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo semilla histórico en: {target_path}"
        )

    df = pd.read_excel(target_path, sheet_name=target_sheet, engine="openpyxl")
    missing_cols = [c for c in EXPECTED_EXCEL_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Faltan columnas requeridas en '{target_path.name}': {missing_cols}"
        )

    df = df.loc[:, list(EXPECTED_EXCEL_COLUMNS)].copy()
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    df = df.sort_values("fecha").reset_index(drop=True)

    if df.isnull().any().any():
        null_counts = df.isnull().sum().to_dict()
        raise ValueError(
            f"Se detectaron valores nulos inesperados en la semilla histórica: {null_counts}"
        )

    return df


def seed_daily_records(
    target_engine: Engine | None = None,
    excel_path: Path | None = None,
    batch_size: int = 1000,
) -> dict[str, Any]:
    """
    Carga de manera idempotente las 3,530 filas de BD 2017-2026.xlsx en daily_records.
    Conserva el año 2020 en la base de datos para auditoría visual epidemiológica y
    no sobrescribe registros existentes en ejecuciones posteriores.
    """
    active_engine = target_engine or default_engine
    init_db(target_engine=active_engine)

    df = load_seed_dataframe(excel_path=excel_path)
    total_excel = len(df)

    with Session(active_engine) as session:
        existing_dates = set(session.scalars(select(DailyRecord.fecha)).all())

        missing_df = df[~df["fecha"].isin(existing_dates)]
        rows_to_insert: list[dict[str, Any]] = []

        for row in missing_df.to_dict("records"):
            rows_to_insert.append(
                {
                    "fecha": row["fecha"],
                    "asma": int(row["Asma"]),
                    "fuente_asma": FuenteAsma.SEED_TESIS,
                    "pm25_mean": float(row["PM2.5_mean"]),
                    "pm25_max": float(row["PM2.5_max"]),
                    "pm25_min": float(row["PM2.5_min"]),
                    "so2_mean": float(row["SO2_mean"]),
                    "so2_max": float(row["SO2_max"]),
                    "so2_min": float(row["SO2_min"]),
                    "temp_mean": float(row["Temp_mean"]),
                    "temp_max": float(row["Temp_max"]),
                    "temp_min": float(row["Temp_min"]),
                    "dtr": float(row["DTR"]),
                    "humedad_mean": float(row["Humedad_mean"]),
                    "humedad_max": float(row["Humedad_max"]),
                    "humedad_min": float(row["Humedad_min"]),
                    "fuente_clima": FuenteClima.MERRA2_SEED,
                }
            )

        is_mariadb = active_engine.dialect.name in {"mysql", "mariadb"}
        for start in range(0, len(rows_to_insert), batch_size):
            chunk = rows_to_insert[start : start + batch_size]
            stmt = insert(DailyRecord).values(chunk)
            if is_mariadb:
                stmt = stmt.prefix_with("IGNORE")
            session.execute(stmt)

        if rows_to_insert:
            session.commit()

        total_in_db = int(
            session.scalar(select(func.count()).select_from(DailyRecord)) or 0
        )

    inserted_count = len(rows_to_insert)
    skipped_count = total_excel - inserted_count
    summary = {
        "total_excel": total_excel,
        "insertados": inserted_count,
        "omitidos_existentes": skipped_count,
        "total_en_bd": total_in_db,
        "fecha_min": str(df["fecha"].min()),
        "fecha_max": str(df["fecha"].max()),
    }
    logger.info(
        "Semilla histórica procesada: %d insertados, %d existentes omitidos, %d total en daily_records (%s a %s).",
        inserted_count,
        skipped_count,
        total_in_db,
        summary["fecha_min"],
        summary["fecha_max"],
    )
    return summary


def daily_records_to_dataframe(session: Session) -> pd.DataFrame:
    """Convierte los registros de daily_records al DataFrame canónico de ingeniería ML."""
    stmt = select(DailyRecord).order_by(DailyRecord.fecha.asc())
    records = session.scalars(stmt).all()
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
        }
        for rec in records
    ]
    return pd.DataFrame(rows, columns=list(EXPECTED_EXCEL_COLUMNS))


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    resultado = seed_daily_records()
    print(f"Resultado de carga semilla: {resultado}")
