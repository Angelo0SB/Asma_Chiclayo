from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class CondicionesAmbientalesOut(BaseModel):
    fecha: date
    pm25_mean: float
    pm25_max: float
    pm25_min: float
    pm25_supera_oms_15: bool
    limite_oms_pm25_24h: float = 15.0
    so2_mean: float
    so2_max: float
    so2_min: float
    temp_mean: float
    temp_max: float
    temp_min: float
    dtr: float
    humedad_mean: float
    humedad_max: float
    humedad_min: float
    unidad_humedad: str = "g/kg"
    fuente_clima: str


class DailyPredictionItemOut(BaseModel):
    fecha: date
    prediccion: float
    asma_real: int | None = None
    alerta_activa: bool
    nivel_riesgo: Literal["BAJO", "MODERADO", "ALERTA_CALIBRADA", "ALERTA_ALTA_P75"]
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    modo_inercia: Literal["REAL", "MIXTO", "RECURSIVO"]
    dias_sin_dato_oficial: int
    fuente_asma: str
    fuente_clima: str
    pm25_mean: float
    so2_mean: float
    temp_mean: float
    dtr: float
    humedad_mean: float


class DailyPredictionsResponseOut(BaseModel):
    modelo: str
    escala: Literal["DIARIA"] = "DIARIA"
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    fecha_inicio: date
    fecha_fin: date
    total_dias: int
    predicciones: list[DailyPredictionItemOut]


class WeeklyPredictionItemOut(BaseModel):
    fecha_domingo: date
    semana_iso: int
    anio_iso: int
    prediccion: float
    asma_real_semanal: int | None = None
    asma_dias_observados: int
    alerta_activa: bool
    nivel_riesgo: Literal["BAJO", "MODERADO", "ALERTA_CALIBRADA", "ALERTA_ALTA_P75"]
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    modo_inercia: Literal["REAL", "MIXTO", "RECURSIVO"]
    dias_sin_dato_oficial: int
    pm25_mean: float
    pm25_max: float
    so2_mean: float
    temp_mean: float
    dtr: float
    humedad_mean: float


class WeeklyPredictionsResponseOut(BaseModel):
    modelo: str
    escala: Literal["SEMANAL"] = "SEMANAL"
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    total_semanas: int
    predicciones: list[WeeklyPredictionItemOut]


class EstadoDatosOut(BaseModel):
    total_registros_diarios: int
    ultima_fecha_asma_oficial: date | None
    ultima_fecha_clima: date | None
    dias_sin_dato_oficial_hoy: int
    ultima_sincronizacion_clima: datetime | None = None
    estado_ultima_sincronizacion: str | None = None
    ultima_sincronizacion_minsa: datetime | None = None
    estado_ultima_sincronizacion_minsa: str | None = None


class DashboardSummaryOut(BaseModel):
    fecha_referencia: date
    zona_horaria: str
    modelo_activo: str
    estado_datos: EstadoDatosOut
    hoy: DailyPredictionItemOut
    manana: DailyPredictionItemOut | None
    semana_epidemiologica_actual: WeeklyPredictionItemOut | None
    pronostico_7_dias: list[DailyPredictionItemOut]
    condiciones_ambientales_chiclayo: CondicionesAmbientalesOut


class HistoryDailyItemOut(BaseModel):
    fecha: date
    asma_real: int | None = None
    prediccion: float | None = None
    alerta_activa: bool | None = None
    nivel_riesgo: str | None = None
    modo_inercia: str | None = None
    dias_sin_dato_oficial: int | None = None
    excluido_modelado_covid19: bool = False
    fuente_asma: str
    fuente_clima: str
    pm25_mean: float
    pm25_max: float
    so2_mean: float
    temp_mean: float
    temp_min: float
    dtr: float
    humedad_mean: float


class HistoryDailyResponseOut(BaseModel):
    modelo: str
    fecha_inicio: date
    fecha_fin: date
    total_registros: int
    nota_metodologica: str = (
        "El año 2020 se conserva en la serie histórica para auditoría visual epidemiológica, "
        "pero se excluye estrictamente de rezagos y predicciones (regla anti-salto temporal)."
    )
    registros: list[HistoryDailyItemOut]


class HistoryWeeklyItemOut(BaseModel):
    fecha_domingo: date
    semana_iso: int
    anio_iso: int
    asma_real_semanal: int | None = None
    asma_dias_observados: int
    prediccion: float
    alerta_activa: bool
    nivel_riesgo: str
    modo_inercia: str
    dias_sin_dato_oficial: int
    pm25_mean: float
    pm25_max: float
    so2_mean: float
    temp_mean: float
    dtr: float
    humedad_mean: float


class HistoryWeeklyResponseOut(BaseModel):
    modelo: str
    fecha_inicio: date | None
    fecha_fin: date | None
    total_semanas: int
    semanas: list[HistoryWeeklyItemOut]


class ShapFactorOut(BaseModel):
    variable: str
    etiqueta: str
    bloque: Literal[
        "Inercia epidemiológica",
        "Contaminantes atmosféricos",
        "Meteorología",
        "Calendario",
    ]
    valor_variable: float
    valor_shap: float
    impacto_multiplicativo: float
    impacto_porcentual: float
    direccion: Literal["incrementa_riesgo", "reduce_riesgo", "neutro"]


class ShapBlockSummaryOut(BaseModel):
    bloque: Literal[
        "Inercia epidemiológica",
        "Contaminantes atmosféricos",
        "Meteorología",
        "Calendario",
    ]
    shap_log_neto: float
    shap_log_abs: float
    participacion_importancia_pct: float
    impacto_multiplicativo_neto: float
    impacto_porcentual_neto: float
    n_variables: int


class ExplicacionOut(BaseModel):
    espacio_shap: Literal["log_margin_ln_y"] = "log_margin_ln_y"
    base_value: float
    base_value_casos: float
    prediccion: float
    verificacion_aditividad_casos: float
    top_factores: list[ShapFactorOut]
    resumen_bloques: list[ShapBlockSummaryOut]


class ExplainResponseOut(BaseModel):
    escala: Literal["DIARIA", "SEMANAL"]
    fecha_objetivo: date
    modelo: str
    asma_real: int | None = None
    prediccion: float
    alerta_activa: bool
    nivel_riesgo: Literal["BAJO", "MODERADO", "ALERTA_CALIBRADA", "ALERTA_ALTA_P75"]
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    modo_inercia: Literal["REAL", "MIXTO", "RECURSIVO"]
    dias_sin_dato_oficial: int
    explicacion: ExplicacionOut


class SimulateRequestIn(BaseModel):
    escala: Literal["DIARIA", "SEMANAL"] = "DIARIA"
    fecha_base: date | None = Field(
        default=None,
        description="Fecha objetivo (o domingo W-SUN en escala semanal). Por defecto usa la fecha más reciente operativa.",
    )
    ventana_exposicion_dias: int = Field(
        default=7,
        ge=1,
        le=35,
        description="Cantidad de días hacia atrás (incluyendo fecha_base) sobre los que se aplica el escenario simulado.",
    )
    pm25_mean: float | None = Field(default=None, ge=0.0, le=500.0)
    pm25_max: float | None = Field(default=None, ge=0.0, le=800.0)
    pm25_min: float | None = Field(default=None, ge=0.0, le=500.0)
    so2_mean: float | None = Field(default=None, ge=0.0, le=200.0)
    so2_max: float | None = Field(default=None, ge=0.0, le=400.0)
    so2_min: float | None = Field(default=None, ge=0.0, le=200.0)
    temp_mean: float | None = Field(default=None, ge=5.0, le=45.0)
    temp_max: float | None = Field(default=None, ge=5.0, le=50.0)
    temp_min: float | None = Field(default=None, ge=0.0, le=40.0)
    dtr: float | None = Field(default=None, ge=0.0, le=25.0)
    humedad_mean: float | None = Field(
        default=None,
        ge=2.0,
        le=30.0,
        description="Humedad específica en g/kg (rango histórico Chiclayo: 9.76–19.37 g/kg).",
    )
    humedad_relativa_pct: float | None = Field(
        default=None,
        ge=5.0,
        le=100.0,
        description="Opcional: humedad relativa en %; se convierte automáticamente a g/kg mediante fórmula psicrométrica.",
    )
    presion_hpa: float = Field(default=1013.25, ge=850.0, le=1060.0)
    top_n: int = Field(default=10, ge=1, le=30)

    @model_validator(mode="after")
    def validar_humedad_unica(self) -> "SimulateRequestIn":
        if self.humedad_mean is not None and self.humedad_relativa_pct is not None:
            raise ValueError(
                "Envíe 'humedad_mean' (g/kg) o 'humedad_relativa_pct' (%), pero no ambos simultáneamente."
            )
        return self


class SimulateResponseOut(BaseModel):
    escala: Literal["DIARIA", "SEMANAL"]
    fecha_objetivo: date
    ventana_exposicion_dias: int
    modelo: str
    modo_inercia: Literal["REAL", "MIXTO", "RECURSIVO"]
    dias_sin_dato_oficial: int
    humedad_especifica_calculada_gkg: float | None = None
    prediccion_base: float
    alerta_activa_base: bool
    nivel_riesgo_base: Literal["BAJO", "MODERADO", "ALERTA_CALIBRADA", "ALERTA_ALTA_P75"]
    prediccion_simulada: float
    alerta_activa_simulada: bool
    nivel_riesgo_simulada: Literal["BAJO", "MODERADO", "ALERTA_CALIBRADA", "ALERTA_ALTA_P75"]
    diferencia_casos: float
    variacion_porcentual: float
    corte_calibrado_f1: float
    umbral_alerta_p75: float
    condiciones_base: dict[str, float]
    condiciones_simuladas: dict[str, float]
    explicabilidad_base: ExplicacionOut
    explicabilidad_simulada: ExplicacionOut


class SyncWeatherRequestIn(BaseModel):
    start_date: date | None = Field(
        default=None,
        description="Fecha inicial opcional (YYYY-MM-DD). Por defecto continúa desde el día siguiente al último registro consolidado.",
    )
    forecast_days_ahead: int = Field(
        default=7,
        ge=1,
        le=14,
        description="Horizonte de pronóstico hacia adelante desde hoy (por defecto 7 días).",
    )


class SyncWeatherResponseOut(BaseModel):
    estado: str
    etl_log_id: int
    sha256: str
    fecha_inicio: date
    fecha_fin: date
    total_dias_ventana: int
    insertados: int
    actualizados: int
    protegidos_seed: int
    dias_archivo: int
    dias_pronostico: int
    humedad_especifica_gkg_rango: dict[str, float]
    mensaje: str


class SyncMinsaRequestIn(BaseModel):
    force: bool = Field(
        default=False,
        description="Si es true, reprocesa el cubo MINSA aunque el SHA-256 no haya cambiado.",
    )


class DiferenciaReconciliacionOut(BaseModel):
    fecha: date
    asma_semilla: int
    asma_minsa: int
    diferencia: int


class ReconciliacionMinsaOut(BaseModel):
    dias_evaluados: int
    dias_coincidentes_exactos: int
    porcentaje_coincidencia_exacta: float
    resumen_2025: dict[str, Any]
    resumen_2026_ene_ago: dict[str, Any]
    diferencias_puntuales: list[DiferenciaReconciliacionOut]


class SyncMinsaResponseOut(BaseModel):
    estado: str
    omitido_por_hash: bool
    etl_log_id: int
    sha256: str
    bytes_descargados: int
    fecha_min_publicada_minsa: date | None = None
    fecha_max_publicada_minsa: date | None = None
    filas_totales_cubo: int | None = None
    dias_actualizados_minsa: int = 0
    dias_con_cero_explicito: int = 0
    sobrescritos_manual_geresa: int = 0
    dias_protegidos_seed: int = 0
    clima_sincronizado_automaticamente: bool = False
    estructura_archivo: dict[str, Any] | None = None
    reconciliacion_tesis: ReconciliacionMinsaOut | None = None
    mensaje: str


class EtlSyncLogItemOut(BaseModel):
    id: int
    tipo: str
    estado: str
    sha256: str | None = None
    filas_procesadas: int
    detalle: str | None = None
    ejecutado_en: datetime


class EtlSyncLogsPaginatedOut(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[EtlSyncLogItemOut]


class ManualCaseItemIn(BaseModel):
    fecha: date
    asma: int = Field(ge=0, le=1000)


class ManualCasesRequestIn(BaseModel):
    registros: list[ManualCaseItemIn] | None = None
    fecha: date | None = None
    asma: int | None = Field(default=None, ge=0, le=1000)
    allow_override_official: bool = Field(
        default=False,
        description="Debe ser true para sobrescribir fechas ya cerradas con SEED_TESIS o MINSA_OFICIAL.",
    )

    @model_validator(mode="after")
    def validar_payload(self) -> "ManualCasesRequestIn":
        if self.registros and len(self.registros) > 0:
            return self
        if self.fecha is not None and self.asma is not None:
            return self
        raise ValueError(
            "Envíe una lista 'registros' con al menos un elemento o el par 'fecha' y 'asma'."
        )

    def to_pairs(self) -> list[tuple[date, int]]:
        if self.registros:
            return [(item.fecha, item.asma) for item in self.registros]
        assert self.fecha is not None and self.asma is not None
        return [(self.fecha, self.asma)]


class ManualCaseUpdatedItemOut(BaseModel):
    fecha: date
    asma: int
    fuente_previa: str
    fuente_actual: str


class ManualCasesResponseOut(BaseModel):
    estado: str
    procesados: int
    fecha_inicio: date
    fecha_fin: date
    registros_actualizados: list[ManualCaseUpdatedItemOut]
    mensaje: str
