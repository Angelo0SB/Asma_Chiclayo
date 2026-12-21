export type EscalaTemporal = "DIARIA" | "SEMANAL";

export type NivelRiesgo =
  | "BAJO"
  | "MODERADO"
  | "ALERTA_CALIBRADA"
  | "ALERTA_ALTA_P75";

export type ModoInercia = "REAL" | "MIXTO" | "RECURSIVO";

export type TipoEtl = "MINSA_ZIP" | "OPEN_METEO";

export type BloqueShap =
  | "Inercia epidemiológica"
  | "Contaminantes atmosféricos"
  | "Meteorología"
  | "Calendario";

export type DireccionShap =
  | "incrementa_riesgo"
  | "reduce_riesgo"
  | "neutro";

export interface HealthModelScaleInfo {
  activo: boolean;
  archivo: string | null;
  n_features: number;
  corte_calibrado_f1: number | null;
  umbral_alerta_p75: number | null;
}

export interface HealthResponse {
  estado: "operativo" | "degradado";
  servicio: string;
  version: string;
  zona_horaria: string;
  timestamp: string;
  base_datos: {
    motor: string;
    conectado: boolean;
    version: string | null;
    registros_diarios_cargados: number;
    rango_fechas: {
      fecha_min: string | null;
      fecha_max: string | null;
    };
    detalle_error?: string;
  };
  modelos_activos: {
    cargados: boolean;
    arquitectura: string;
    escala_diaria: HealthModelScaleInfo;
    escala_semanal: HealthModelScaleInfo;
  };
}

export interface CondicionesAmbientales {
  fecha: string;
  pm25_mean: number;
  pm25_max: number;
  pm25_min: number;
  pm25_supera_oms_15: boolean;
  limite_oms_pm25_24h: number;
  so2_mean: number;
  so2_max: number;
  so2_min: number;
  temp_mean: number;
  temp_max: number;
  temp_min: number;
  dtr: number;
  humedad_mean: number;
  humedad_max: number;
  humedad_min: number;
  unidad_humedad: string;
  fuente_clima: string;
}

export interface DailyPredictionItem {
  fecha: string;
  prediccion: number;
  asma_real: number | null;
  alerta_activa: boolean;
  nivel_riesgo: NivelRiesgo;
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  modo_inercia: ModoInercia;
  dias_sin_dato_oficial: number;
  fuente_asma: string;
  fuente_clima: string;
  pm25_mean: number;
  so2_mean: number;
  temp_mean: number;
  dtr: number;
  humedad_mean: number;
}

export interface DailyPredictionsResponse {
  modelo: string;
  escala: "DIARIA";
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  fecha_inicio: string;
  fecha_fin: string;
  total_dias: number;
  predicciones: DailyPredictionItem[];
}

export interface WeeklyPredictionItem {
  fecha_domingo: string;
  semana_iso: number;
  anio_iso: number;
  prediccion: number;
  asma_real_semanal: number | null;
  asma_dias_observados: number;
  alerta_activa: boolean;
  nivel_riesgo: NivelRiesgo;
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  modo_inercia: ModoInercia;
  dias_sin_dato_oficial: number;
  pm25_mean: number;
  pm25_max: number;
  so2_mean: number;
  temp_mean: number;
  dtr: number;
  humedad_mean: number;
}

export interface WeeklyPredictionsResponse {
  modelo: string;
  escala: "SEMANAL";
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  total_semanas: number;
  predicciones: WeeklyPredictionItem[];
}

export interface EstadoDatos {
  total_registros_diarios: number;
  ultima_fecha_asma_oficial: string | null;
  ultima_fecha_clima: string | null;
  dias_sin_dato_oficial_hoy: number;
  ultima_sincronizacion_clima: string | null;
  estado_ultima_sincronizacion: string | null;
  ultima_sincronizacion_minsa: string | null;
  estado_ultima_sincronizacion_minsa: string | null;
}

export interface DashboardSummary {
  fecha_referencia: string;
  zona_horaria: string;
  modelo_activo: string;
  estado_datos: EstadoDatos;
  hoy: DailyPredictionItem;
  manana: DailyPredictionItem | null;
  semana_epidemiologica_actual: WeeklyPredictionItem | null;
  pronostico_7_dias: DailyPredictionItem[];
  condiciones_ambientales_chiclayo: CondicionesAmbientales;
}

export interface HistoryDailyItem {
  fecha: string;
  asma_real: number | null;
  prediccion: number | null;
  alerta_activa: boolean | null;
  nivel_riesgo: string | null;
  modo_inercia: string | null;
  dias_sin_dato_oficial: number | null;
  excluido_modelado_covid19: boolean;
  fuente_asma: string;
  fuente_clima: string;
  pm25_mean: number;
  pm25_max: number;
  so2_mean: number;
  temp_mean: number;
  temp_min: number;
  dtr: number;
  humedad_mean: number;
}

export interface HistoryDailyResponse {
  modelo: string;
  fecha_inicio: string;
  fecha_fin: string;
  total_registros: number;
  nota_metodologica: string;
  registros: HistoryDailyItem[];
}

export interface HistoryWeeklyItem {
  fecha_domingo: string;
  semana_iso: number;
  anio_iso: number;
  asma_real_semanal: number | null;
  asma_dias_observados: number;
  prediccion: number;
  alerta_activa: boolean;
  nivel_riesgo: string;
  modo_inercia: string;
  dias_sin_dato_oficial: number;
  pm25_mean: number;
  pm25_max: number;
  so2_mean: number;
  temp_mean: number;
  dtr: number;
  humedad_mean: number;
}

export interface HistoryWeeklyResponse {
  modelo: string;
  fecha_inicio: string | null;
  fecha_fin: string | null;
  total_semanas: number;
  semanas: HistoryWeeklyItem[];
}

export interface ShapFactor {
  variable: string;
  etiqueta: string;
  bloque: BloqueShap;
  valor_variable: number;
  valor_shap: number;
  impacto_multiplicativo: number;
  impacto_porcentual: number;
  direccion: DireccionShap;
}

export interface ShapBlockSummary {
  bloque: BloqueShap;
  shap_log_neto: number;
  shap_log_abs: number;
  participacion_importancia_pct: number;
  impacto_multiplicativo_neto: number;
  impacto_porcentual_neto: number;
  n_variables: number;
}

export interface ExplicacionShap {
  espacio_shap: "log_margin_ln_y";
  base_value: number;
  base_value_casos: number;
  prediccion: number;
  verificacion_aditividad_casos: number;
  top_factores: ShapFactor[];
  resumen_bloques: ShapBlockSummary[];
}

export interface ExplainResponse {
  escala: EscalaTemporal;
  fecha_objetivo: string;
  modelo: string;
  asma_real: number | null;
  prediccion: number;
  alerta_activa: boolean;
  nivel_riesgo: NivelRiesgo;
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  modo_inercia: ModoInercia;
  dias_sin_dato_oficial: number;
  explicacion: ExplicacionShap;
}

export interface SimulateRequest {
  escala: EscalaTemporal;
  fecha_base?: string | null;
  ventana_exposicion_dias?: number;
  pm25_mean?: number | null;
  pm25_max?: number | null;
  pm25_min?: number | null;
  so2_mean?: number | null;
  so2_max?: number | null;
  so2_min?: number | null;
  temp_mean?: number | null;
  temp_max?: number | null;
  temp_min?: number | null;
  dtr?: number | null;
  humedad_mean?: number | null;
  humedad_relativa_pct?: number | null;
  presion_hpa?: number;
  top_n?: number;
}

export interface SimulateResponse {
  escala: EscalaTemporal;
  fecha_objetivo: string;
  ventana_exposicion_dias: number;
  modelo: string;
  modo_inercia: ModoInercia;
  dias_sin_dato_oficial: number;
  humedad_especifica_calculada_gkg: number | null;
  prediccion_base: number;
  alerta_activa_base: boolean;
  nivel_riesgo_base: NivelRiesgo;
  prediccion_simulada: number;
  alerta_activa_simulada: boolean;
  nivel_riesgo_simulada: NivelRiesgo;
  diferencia_casos: number;
  variacion_porcentual: number;
  corte_calibrado_f1: number;
  umbral_alerta_p75: number;
  condiciones_base: Record<string, number>;
  condiciones_simuladas: Record<string, number>;
  explicabilidad_base: ExplicacionShap;
  explicabilidad_simulada: ExplicacionShap;
}

export interface SyncWeatherRequest {
  start_date?: string | null;
  forecast_days_ahead?: number;
}

export interface SyncWeatherResponse {
  estado: string;
  etl_log_id: number;
  sha256: string;
  fecha_inicio: string;
  fecha_fin: string;
  total_dias_ventana: number;
  insertados: number;
  actualizados: number;
  protegidos_seed: number;
  dias_archivo: number;
  dias_pronostico: number;
  humedad_especifica_gkg_rango: Record<string, number>;
  mensaje: string;
}

export interface DiferenciaReconciliacion {
  fecha: string;
  asma_semilla: number;
  asma_minsa: number;
  diferencia: number;
}

export interface ReconciliacionMinsa {
  dias_evaluados: number;
  dias_coincidentes_exactos: number;
  porcentaje_coincidencia_exacta: number;
  resumen_2025: {
    dias: number;
    dias_exactos: number;
    total_casos_semilla: number;
    total_casos_minsa: number;
  };
  resumen_2026_ene_ago: {
    dias: number;
    dias_exactos: number;
    total_casos_semilla: number;
    total_casos_minsa: number;
  };
  diferencias_puntuales: DiferenciaReconciliacion[];
}

export interface SyncMinsaResponse {
  estado: string;
  omitido_por_hash: boolean;
  etl_log_id: number;
  sha256: string;
  bytes_descargados: number;
  fecha_min_publicada_minsa: string | null;
  fecha_max_publicada_minsa: string | null;
  filas_totales_cubo: number | null;
  dias_actualizados_minsa: number;
  dias_con_cero_explicito: number;
  sobrescritos_manual_geresa: number;
  dias_protegidos_seed: number;
  clima_sincronizado_automaticamente: boolean;
  estructura_archivo: Record<string, unknown> | null;
  reconciliacion_tesis: ReconciliacionMinsa | null;
  mensaje: string;
}

export interface EtlSyncLogItem {
  id: number;
  tipo: string;
  estado: string;
  sha256: string | null;
  filas_procesadas: number;
  detalle: string | null;
  ejecutado_en: string;
}

export interface EtlSyncLogsPaginated {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: EtlSyncLogItem[];
}

export interface ManualCaseItemIn {
  fecha: string;
  asma: number;
}

export interface ManualCasesRequest {
  registros?: ManualCaseItemIn[];
  fecha?: string;
  asma?: number;
  allow_override_official?: boolean;
}

export interface ManualCaseUpdatedItem {
  fecha: string;
  asma: number;
  fuente_previa: string;
  fuente_actual: string;
}

export interface ManualCasesResponse {
  estado: string;
  procesados: number;
  fecha_inicio: string;
  fecha_fin: string;
  registros_actualizados: ManualCaseUpdatedItem[];
  mensaje: string;
}
