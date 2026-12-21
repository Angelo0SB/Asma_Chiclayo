import csv
from datetime import date, datetime, timedelta
import io
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import DailyRecord, FuenteAsma
from app.services.open_meteo_service import OpenMeteoService

PROTECTED_OFFICIAL_SOURCES: frozenset[FuenteAsma] = frozenset(
    {FuenteAsma.SEED_TESIS, FuenteAsma.MINSA_OFICIAL}
)


def _parsear_fecha_flexible(raw_val: str, line_num: int) -> date:
    val = raw_val.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(val, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Línea {line_num}: formato de fecha inválido '{val}' (use YYYY-MM-DD o DD/MM/YYYY)."
    )


def parsear_csv_casos(raw_bytes: bytes) -> list[tuple[date, int]]:
    """
    Parsea un archivo CSV con columnas 'fecha' y 'asma' (delimitado por ',' o ';')
    validando fechas y conteos enteros no negativos.
    """
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError("El archivo CSV está vacío.")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise ValueError(
            "El archivo CSV debe contener una fila de encabezados y al menos una fila de datos."
        )

    header_line = lines[0]
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","
    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    if reader.fieldnames is None:
        raise ValueError("No se pudieron detectar los encabezados del archivo CSV.")

    normalized_fields = {
        f.strip().lower(): f for f in reader.fieldnames if f is not None
    }
    if "fecha" not in normalized_fields or "asma" not in normalized_fields:
        raise ValueError(
            "El CSV debe incluir obligatoriamente las columnas 'fecha' y 'asma'."
        )

    col_fecha = normalized_fields["fecha"]
    col_asma = normalized_fields["asma"]

    registros: list[tuple[date, int]] = []
    for idx, row in enumerate(reader, start=2):
        raw_fecha = (row.get(col_fecha) or "").strip()
        raw_asma = (row.get(col_asma) or "").strip()
        if not raw_fecha and not raw_asma:
            continue
        if not raw_fecha or not raw_asma:
            raise ValueError(
                f"Línea {idx}: valores incompletos en columnas 'fecha' o 'asma'."
            )
        fecha_dt = _parsear_fecha_flexible(raw_fecha, line_num=idx)
        try:
            casos_int = int(float(raw_asma)) if "." in raw_asma else int(raw_asma)
        except ValueError as exc:
            raise ValueError(
                f"Línea {idx}: el valor de 'asma' ('{raw_asma}') no es un entero válido."
            ) from exc
        if casos_int < 0:
            raise ValueError(
                f"Línea {idx}: el conteo de 'asma' ({casos_int}) no puede ser negativo."
            )
        registros.append((fecha_dt, casos_int))

    if not registros:
        raise ValueError("No se encontraron registros válidos dentro del archivo CSV.")
    return registros


def upsert_casos_manuales(
    db: Session,
    registros: list[tuple[date, int]],
    allow_override_official: bool = False,
    weather_service: OpenMeteoService | None = None,
) -> dict[str, Any]:
    """
    Registra o actualiza conteos diarios recientes bajo fuente MANUAL_GERESA
    para cubrir la brecha mensual hasta la publicación oficial de MINSA.
    Impide sobrescribir SEED_TESIS o MINSA_OFICIAL salvo confirmación explícita.
    """
    if not registros:
        raise ValueError("Debe proporcionar al menos un registro diario (fecha, asma).")

    dedup: dict[date, int] = {}
    for fecha_dt, casos in registros:
        if casos < 0:
            raise ValueError(
                f"Conteo de asma negativo no permitido para {fecha_dt.isoformat()}: {casos}."
            )
        dedup[fecha_dt] = int(casos)

    ordered_dates = sorted(dedup.keys())
    settings = get_settings()
    lima_today = datetime.now(ZoneInfo(settings.TZ)).date()
    max_weather_horizon = lima_today + timedelta(days=7)

    existing_rows = db.scalars(
        select(DailyRecord).where(DailyRecord.fecha.in_(ordered_dates))
    ).all()
    by_date = {r.fecha: r for r in existing_rows}

    missing_dates = [d for d in ordered_dates if d not in by_date]
    if missing_dates:
        reachable = [d for d in missing_dates if d <= max_weather_horizon]
        if reachable and len(reachable) == len(missing_dates):
            svc = weather_service or OpenMeteoService()
            svc.sync_weather(db=db, start_date=min(missing_dates))
            existing_rows = db.scalars(
                select(DailyRecord).where(DailyRecord.fecha.in_(ordered_dates))
            ).all()
            by_date = {r.fecha: r for r in existing_rows}
            missing_dates = [d for d in ordered_dates if d not in by_date]

    if missing_dates:
        raise LookupError(
            "Las siguientes fechas no cuentan con registro climático en base de datos "
            f"(fuera del horizonte disponible hasta {max_weather_horizon.isoformat()}): "
            f"{[d.isoformat() for d in missing_dates]}"
        )

    if not allow_override_official:
        protegidas = [
            f"{d.isoformat()} ({by_date[d].fuente_asma.value})"
            for d in ordered_dates
            if by_date[d].fuente_asma in PROTECTED_OFFICIAL_SOURCES
        ]
        if protegidas:
            raise PermissionError(
                "No se pueden sobrescribir fechas con dato oficial protegido "
                "(SEED_TESIS o MINSA_OFICIAL) sin 'allow_override_official=true': "
                + ", ".join(protegidas[:10])
            )

    detalle_items: list[dict[str, Any]] = []
    for d in ordered_dates:
        rec = by_date[d]
        fuente_previa = rec.fuente_asma.value
        rec.asma = dedup[d]
        rec.fuente_asma = FuenteAsma.MANUAL_GERESA
        detalle_items.append(
            {
                "fecha": d.isoformat(),
                "asma": dedup[d],
                "fuente_previa": fuente_previa,
                "fuente_actual": FuenteAsma.MANUAL_GERESA.value,
            }
        )

    db.commit()
    return {
        "estado": "COMPLETADO",
        "procesados": len(detalle_items),
        "fecha_inicio": ordered_dates[0].isoformat(),
        "fecha_fin": ordered_dates[-1].isoformat(),
        "registros_actualizados": detalle_items,
        "mensaje": (
            f"Se registraron {len(detalle_items)} días con fuente MANUAL_GERESA "
            f"({ordered_dates[0].isoformat()} a {ordered_dates[-1].isoformat()})."
        ),
    }
