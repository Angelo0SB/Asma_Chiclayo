from datetime import date, datetime
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Double,
    Enum as SAEnum,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _enum_values(enum_cls: type[Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class FuenteAsma(str, Enum):
    SEED_TESIS = "SEED_TESIS"
    MINSA_OFICIAL = "MINSA_OFICIAL"
    MANUAL_GERESA = "MANUAL_GERESA"
    PENDIENTE = "PENDIENTE"


class FuenteClima(str, Enum):
    MERRA2_SEED = "MERRA2_SEED"
    OPEN_METEO_ARCHIVE = "OPEN_METEO_ARCHIVE"
    OPEN_METEO_FORECAST = "OPEN_METEO_FORECAST"


class EscalaPrediccion(str, Enum):
    DIARIA = "DIARIA"
    SEMANAL = "SEMANAL"


class NivelRiesgo(str, Enum):
    BAJO = "BAJO"
    MODERADO = "MODERADO"
    ALERTA_CALIBRADA = "ALERTA_CALIBRADA"
    ALERTA_ALTA_P75 = "ALERTA_ALTA_P75"


class ModoInercia(str, Enum):
    REAL = "REAL"
    MIXTO = "MIXTO"
    RECURSIVO = "RECURSIVO"


class TipoEtl(str, Enum):
    MINSA_ZIP = "MINSA_ZIP"
    OPEN_METEO = "OPEN_METEO"


class DailyRecord(Base):
    """Registro diario consolidado de emergencias por asma y variables ambientales."""

    __tablename__ = "daily_records"

    fecha: Mapped[date] = mapped_column(Date, primary_key=True)
    asma: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuente_asma: Mapped[FuenteAsma] = mapped_column(
        SAEnum(
            FuenteAsma,
            name="fuente_asma_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
        default=FuenteAsma.SEED_TESIS,
    )

    # 13 variables ambientales diarias (humedad específica estrictamente en g/kg)
    pm25_mean: Mapped[float] = mapped_column(Double, nullable=False)
    pm25_max: Mapped[float] = mapped_column(Double, nullable=False)
    pm25_min: Mapped[float] = mapped_column(Double, nullable=False)

    so2_mean: Mapped[float] = mapped_column(Double, nullable=False)
    so2_max: Mapped[float] = mapped_column(Double, nullable=False)
    so2_min: Mapped[float] = mapped_column(Double, nullable=False)

    temp_mean: Mapped[float] = mapped_column(Double, nullable=False)
    temp_max: Mapped[float] = mapped_column(Double, nullable=False)
    temp_min: Mapped[float] = mapped_column(Double, nullable=False)
    dtr: Mapped[float] = mapped_column(Double, nullable=False)

    humedad_mean: Mapped[float] = mapped_column(Double, nullable=False)
    humedad_max: Mapped[float] = mapped_column(Double, nullable=False)
    humedad_min: Mapped[float] = mapped_column(Double, nullable=False)

    fuente_clima: Mapped[FuenteClima] = mapped_column(
        SAEnum(
            FuenteClima,
            name="fuente_clima_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
        default=FuenteClima.MERRA2_SEED,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class PredictionLog(Base):
    """Bitácora auditable de predicciones emitidas y su desglose TreeSHAP."""

    __tablename__ = "predictions_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    escala: Mapped[EscalaPrediccion] = mapped_column(
        SAEnum(
            EscalaPrediccion,
            name="escala_prediccion_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    fecha_objetivo: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    prediccion: Mapped[float] = mapped_column(Double, nullable=False)
    alerta_activa: Mapped[bool] = mapped_column(Boolean, nullable=False)
    nivel_riesgo: Mapped[NivelRiesgo] = mapped_column(
        SAEnum(
            NivelRiesgo,
            name="nivel_riesgo_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    modo_inercia: Mapped[ModoInercia] = mapped_column(
        SAEnum(
            ModoInercia,
            name="modo_inercia_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    shap_json: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )


class EtlSyncLog(Base):
    """Historial de ejecuciones ETL (cubo oficial MINSA y clima/aire Open-Meteo)."""

    __tablename__ = "etl_sync_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipo: Mapped[TipoEtl] = mapped_column(
        SAEnum(
            TipoEtl,
            name="tipo_etl_enum",
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    estado: Mapped[str] = mapped_column(String(32), nullable=False)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    filas_procesadas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    detalle: Mapped[str | None] = mapped_column(Text, nullable=True)
    ejecutado_en: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )
