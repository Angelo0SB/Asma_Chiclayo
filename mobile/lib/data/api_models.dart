import '../core/epidemiology_constants.dart';

double _toDouble(dynamic value, [double fallback = 0.0]) {
  if (value == null) return fallback;
  if (value is num) return value.toDouble();
  return double.tryParse(value.toString()) ?? fallback;
}

double? _toNullableDouble(dynamic value) {
  if (value == null) return null;
  if (value is num) return value.toDouble();
  return double.tryParse(value.toString());
}

int _toInt(dynamic value, [int fallback = 0]) {
  if (value == null) return fallback;
  if (value is int) return value;
  if (value is num) return value.toInt();
  return int.tryParse(value.toString()) ?? fallback;
}

int? _toNullableInt(dynamic value) {
  if (value == null) return null;
  if (value is int) return value;
  if (value is num) return value.toInt();
  return int.tryParse(value.toString());
}

bool _toBool(dynamic value, [bool fallback = false]) {
  if (value is bool) return value;
  if (value is num) return value != 0;
  if (value is String) {
    final lower = value.trim().toLowerCase();
    if (lower == 'true' || lower == '1') return true;
    if (lower == 'false' || lower == '0') return false;
  }
  return fallback;
}

Map<String, dynamic> _asMap(dynamic value) {
  if (value is Map<String, dynamic>) return value;
  if (value is Map) return Map<String, dynamic>.from(value);
  return <String, dynamic>{};
}

class DateRangeHealth {
  final String? fechaMin;
  final String? fechaMax;

  const DateRangeHealth({this.fechaMin, this.fechaMax});

  factory DateRangeHealth.fromJson(Map<String, dynamic> json) {
    return DateRangeHealth(
      fechaMin: json['fecha_min']?.toString(),
      fechaMax: json['fecha_max']?.toString(),
    );
  }
}

class BaseDatosHealth {
  final String motor;
  final bool conectado;
  final String? version;
  final int registrosDiariosCargados;
  final DateRangeHealth? rangoFechas;
  final String? detalleError;

  const BaseDatosHealth({
    required this.motor,
    required this.conectado,
    this.version,
    required this.registrosDiariosCargados,
    this.rangoFechas,
    this.detalleError,
  });

  factory BaseDatosHealth.fromJson(Map<String, dynamic> json) {
    return BaseDatosHealth(
      motor: json['motor']?.toString() ?? 'MariaDB',
      conectado: _toBool(json['conectado']),
      version: json['version']?.toString(),
      registrosDiariosCargados: _toInt(json['registros_diarios_cargados']),
      rangoFechas: json['rango_fechas'] != null
          ? DateRangeHealth.fromJson(_asMap(json['rango_fechas']))
          : null,
      detalleError: json['detalle_error']?.toString(),
    );
  }
}

class ModelScaleHealth {
  final bool activo;
  final String archivo;
  final int nFeatures;
  final double corteCalibradoF1;
  final double umbralAlertaP75;

  const ModelScaleHealth({
    required this.activo,
    required this.archivo,
    required this.nFeatures,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
  });

  factory ModelScaleHealth.fromJson(Map<String, dynamic> json) {
    return ModelScaleHealth(
      activo: _toBool(json['activo']),
      archivo: json['archivo']?.toString() ?? '',
      nFeatures: _toInt(json['n_features']),
      corteCalibradoF1: _toDouble(json['corte_calibrado_f1']),
      umbralAlertaP75: _toDouble(json['umbral_alerta_p75']),
    );
  }
}

class ModelosActivosHealth {
  final bool cargados;
  final String arquitectura;
  final ModelScaleHealth? escalaDiaria;
  final ModelScaleHealth? escalaSemanal;

  const ModelosActivosHealth({
    required this.cargados,
    required this.arquitectura,
    this.escalaDiaria,
    this.escalaSemanal,
  });

  factory ModelosActivosHealth.fromJson(Map<String, dynamic> json) {
    return ModelosActivosHealth(
      cargados: _toBool(json['cargados']),
      arquitectura: json['arquitectura']?.toString() ?? 'LightGBM Poisson',
      escalaDiaria: json['escala_diaria'] != null
          ? ModelScaleHealth.fromJson(_asMap(json['escala_diaria']))
          : null,
      escalaSemanal: json['escala_semanal'] != null
          ? ModelScaleHealth.fromJson(_asMap(json['escala_semanal']))
          : null,
    );
  }
}

class HealthResponse {
  final String estado;
  final String servicio;
  final String version;
  final String zonaHoraria;
  final String timestamp;
  final BaseDatosHealth baseDatos;
  final ModelosActivosHealth modelosActivos;

  const HealthResponse({
    required this.estado,
    required this.servicio,
    required this.version,
    required this.zonaHoraria,
    required this.timestamp,
    required this.baseDatos,
    required this.modelosActivos,
  });

  bool get isOperativo => estado.trim().toLowerCase() == 'operativo';

  factory HealthResponse.fromJson(Map<String, dynamic> json) {
    return HealthResponse(
      estado: json['estado']?.toString() ?? 'desconocido',
      servicio: json['servicio']?.toString() ?? '',
      version: json['version']?.toString() ?? '',
      zonaHoraria: json['zona_horaria']?.toString() ?? 'America/Lima',
      timestamp: json['timestamp']?.toString() ?? '',
      baseDatos: BaseDatosHealth.fromJson(_asMap(json['base_datos'])),
      modelosActivos:
          ModelosActivosHealth.fromJson(_asMap(json['modelos_activos'])),
    );
  }
}

class CondicionesAmbientales {
  final String fecha;
  final double? pm25Mean;
  final double? pm25Max;
  final double? pm25Min;
  final bool pm25SuperaOms15;
  final double limiteOmsPm2524h;
  final double? so2Mean;
  final double? so2Max;
  final double? so2Min;
  final double? tempMean;
  final double? tempMax;
  final double? tempMin;
  final double? dtr;
  final double? humedadMean;
  final double? humedadMax;
  final double? humedadMin;
  final String unidadHumedad;
  final String? fuenteClima;

  const CondicionesAmbientales({
    required this.fecha,
    this.pm25Mean,
    this.pm25Max,
    this.pm25Min,
    required this.pm25SuperaOms15,
    required this.limiteOmsPm2524h,
    this.so2Mean,
    this.so2Max,
    this.so2Min,
    this.tempMean,
    this.tempMax,
    this.tempMin,
    this.dtr,
    this.humedadMean,
    this.humedadMax,
    this.humedadMin,
    required this.unidadHumedad,
    this.fuenteClima,
  });

  factory CondicionesAmbientales.fromJson(Map<String, dynamic> json) {
    return CondicionesAmbientales(
      fecha: json['fecha']?.toString() ?? '',
      pm25Mean: _toNullableDouble(json['pm25_mean']),
      pm25Max: _toNullableDouble(json['pm25_max']),
      pm25Min: _toNullableDouble(json['pm25_min']),
      pm25SuperaOms15: _toBool(json['pm25_supera_oms_15']),
      limiteOmsPm2524h: _toDouble(
        json['limite_oms_pm25_24h'],
        EpidemiologyConstants.omsPm25Limite24h,
      ),
      so2Mean: _toNullableDouble(json['so2_mean']),
      so2Max: _toNullableDouble(json['so2_max']),
      so2Min: _toNullableDouble(json['so2_min']),
      tempMean: _toNullableDouble(json['temp_mean']),
      tempMax: _toNullableDouble(json['temp_max']),
      tempMin: _toNullableDouble(json['temp_min']),
      dtr: _toNullableDouble(json['dtr']),
      humedadMean: _toNullableDouble(json['humedad_mean']),
      humedadMax: _toNullableDouble(json['humedad_max']),
      humedadMin: _toNullableDouble(json['humedad_min']),
      unidadHumedad: json['unidad_humedad']?.toString() ?? 'g/kg',
      fuenteClima: json['fuente_clima']?.toString(),
    );
  }
}

class DailyPredictionItem {
  final String fecha;
  final double prediccion;
  final int? asmaReal;
  final bool alertaActiva;
  final NivelRiesgo nivelRiesgo;
  final double corteCalibradoF1;
  final double umbralAlertaP75;
  final ModoInercia modoInercia;
  final int diasSinDatoOficial;
  final String? fuenteAsma;
  final String? fuenteClima;
  final double? pm25Mean;
  final double? so2Mean;
  final double? tempMean;
  final double? dtr;
  final double? humedadMean;

  const DailyPredictionItem({
    required this.fecha,
    required this.prediccion,
    this.asmaReal,
    required this.alertaActiva,
    required this.nivelRiesgo,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
    required this.modoInercia,
    required this.diasSinDatoOficial,
    this.fuenteAsma,
    this.fuenteClima,
    this.pm25Mean,
    this.so2Mean,
    this.tempMean,
    this.dtr,
    this.humedadMean,
  });

  factory DailyPredictionItem.fromJson(Map<String, dynamic> json) {
    final pred = _toDouble(json['prediccion']);
    final corte = _toDouble(
      json['corte_calibrado_f1'],
      EpidemiologyConstants.corteCalibradoF1Diario,
    );
    final p75 = _toDouble(
      json['umbral_alerta_p75'],
      EpidemiologyConstants.umbralAlertaP75Diario,
    );
    return DailyPredictionItem(
      fecha: json['fecha']?.toString() ?? '',
      prediccion: pred,
      asmaReal: _toNullableInt(json['asma_real']),
      alertaActiva: _toBool(json['alerta_activa']),
      nivelRiesgo: parseNivelRiesgo(
        json['nivel_riesgo']?.toString(),
        prediccion: pred,
        corteF1: corte,
        umbralP75: p75,
      ),
      corteCalibradoF1: corte,
      umbralAlertaP75: p75,
      modoInercia: parseModoInercia(json['modo_inercia']?.toString()),
      diasSinDatoOficial: _toInt(json['dias_sin_dato_oficial']),
      fuenteAsma: json['fuente_asma']?.toString(),
      fuenteClima: json['fuente_clima']?.toString(),
      pm25Mean: _toNullableDouble(json['pm25_mean']),
      so2Mean: _toNullableDouble(json['so2_mean']),
      tempMean: _toNullableDouble(json['temp_mean']),
      dtr: _toNullableDouble(json['dtr']),
      humedadMean: _toNullableDouble(json['humedad_mean']),
    );
  }
}

class DailyPredictionsResponse {
  final String modelo;
  final String escala;
  final double corteCalibradoF1;
  final double umbralAlertaP75;
  final String fechaInicio;
  final String fechaFin;
  final int totalDias;
  final List<DailyPredictionItem> predicciones;

  const DailyPredictionsResponse({
    required this.modelo,
    required this.escala,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
    required this.fechaInicio,
    required this.fechaFin,
    required this.totalDias,
    required this.predicciones,
  });

  factory DailyPredictionsResponse.fromJson(Map<String, dynamic> json) {
    final rawList = (json['predicciones'] as List<dynamic>? ?? const []);
    return DailyPredictionsResponse(
      modelo: json['modelo']?.toString() ??
          EpidemiologyConstants.officialModelLabel,
      escala: json['escala']?.toString() ?? 'DIARIA',
      corteCalibradoF1: _toDouble(
        json['corte_calibrado_f1'],
        EpidemiologyConstants.corteCalibradoF1Diario,
      ),
      umbralAlertaP75: _toDouble(
        json['umbral_alerta_p75'],
        EpidemiologyConstants.umbralAlertaP75Diario,
      ),
      fechaInicio: json['fecha_inicio']?.toString() ?? '',
      fechaFin: json['fecha_fin']?.toString() ?? '',
      totalDias: _toInt(json['total_dias'], rawList.length),
      predicciones: rawList
          .map((item) => DailyPredictionItem.fromJson(_asMap(item)))
          .toList(),
    );
  }
}

class WeeklyPredictionItem {
  final String fechaDomingo;
  final int semanaIso;
  final int anioIso;
  final double prediccion;
  final int? asmaRealSemanal;
  final int asmaDiasObservados;
  final bool alertaActiva;
  final NivelRiesgo nivelRiesgo;
  final double corteCalibradoF1;
  final double umbralAlertaP75;
  final ModoInercia modoInercia;
  final int diasSinDatoOficial;
  final double? pm25Mean;
  final double? pm25Max;
  final double? so2Mean;
  final double? tempMean;
  final double? dtr;
  final double? humedadMean;

  const WeeklyPredictionItem({
    required this.fechaDomingo,
    required this.semanaIso,
    required this.anioIso,
    required this.prediccion,
    this.asmaRealSemanal,
    required this.asmaDiasObservados,
    required this.alertaActiva,
    required this.nivelRiesgo,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
    required this.modoInercia,
    required this.diasSinDatoOficial,
    this.pm25Mean,
    this.pm25Max,
    this.so2Mean,
    this.tempMean,
    this.dtr,
    this.humedadMean,
  });

  String get labelSemana =>
      'SE ${semanaIso.toString().padLeft(2, '0')} · $anioIso';

  factory WeeklyPredictionItem.fromJson(Map<String, dynamic> json) {
    final pred = _toDouble(json['prediccion']);
    final corte = _toDouble(
      json['corte_calibrado_f1'],
      EpidemiologyConstants.corteCalibradoF1Semanal,
    );
    final p75 = _toDouble(
      json['umbral_alerta_p75'],
      EpidemiologyConstants.umbralAlertaP75Semanal,
    );
    return WeeklyPredictionItem(
      fechaDomingo: json['fecha_domingo']?.toString() ?? '',
      semanaIso: _toInt(json['semana_iso']),
      anioIso: _toInt(json['anio_iso']),
      prediccion: pred,
      asmaRealSemanal: _toNullableInt(json['asma_real_semanal']),
      asmaDiasObservados: _toInt(json['asma_dias_observados']),
      alertaActiva: _toBool(json['alerta_activa']),
      nivelRiesgo: parseNivelRiesgo(
        json['nivel_riesgo']?.toString(),
        prediccion: pred,
        corteF1: corte,
        umbralP75: p75,
      ),
      corteCalibradoF1: corte,
      umbralAlertaP75: p75,
      modoInercia: parseModoInercia(json['modo_inercia']?.toString()),
      diasSinDatoOficial: _toInt(json['dias_sin_dato_oficial']),
      pm25Mean: _toNullableDouble(json['pm25_mean']),
      pm25Max: _toNullableDouble(json['pm25_max']),
      so2Mean: _toNullableDouble(json['so2_mean']),
      tempMean: _toNullableDouble(json['temp_mean']),
      dtr: _toNullableDouble(json['dtr']),
      humedadMean: _toNullableDouble(json['humedad_mean']),
    );
  }
}

class WeeklyPredictionsResponse {
  final String modelo;
  final String escala;
  final double corteCalibradoF1;
  final double umbralAlertaP75;
  final int totalSemanas;
  final List<WeeklyPredictionItem> predicciones;

  const WeeklyPredictionsResponse({
    required this.modelo,
    required this.escala,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
    required this.totalSemanas,
    required this.predicciones,
  });

  factory WeeklyPredictionsResponse.fromJson(Map<String, dynamic> json) {
    final rawList = (json['predicciones'] as List<dynamic>? ?? const []);
    return WeeklyPredictionsResponse(
      modelo: json['modelo']?.toString() ??
          EpidemiologyConstants.officialModelLabel,
      escala: json['escala']?.toString() ?? 'SEMANAL_WSUN',
      corteCalibradoF1: _toDouble(
        json['corte_calibrado_f1'],
        EpidemiologyConstants.corteCalibradoF1Semanal,
      ),
      umbralAlertaP75: _toDouble(
        json['umbral_alerta_p75'],
        EpidemiologyConstants.umbralAlertaP75Semanal,
      ),
      totalSemanas: _toInt(json['total_semanas'], rawList.length),
      predicciones: rawList
          .map((item) => WeeklyPredictionItem.fromJson(_asMap(item)))
          .toList(),
    );
  }
}

class EstadoDatos {
  final int totalRegistrosDiarios;
  final String? ultimaFechaAsmaOficial;
  final String? ultimaFechaClima;
  final int diasSinDatoOficialHoy;
  final String? ultimaSincronizacionClima;
  final String? estadoUltimaSincronizacion;
  final String? ultimaSincronizacionMinsa;
  final String? estadoUltimaSincronizacionMinsa;

  const EstadoDatos({
    required this.totalRegistrosDiarios,
    this.ultimaFechaAsmaOficial,
    this.ultimaFechaClima,
    required this.diasSinDatoOficialHoy,
    this.ultimaSincronizacionClima,
    this.estadoUltimaSincronizacion,
    this.ultimaSincronizacionMinsa,
    this.estadoUltimaSincronizacionMinsa,
  });

  factory EstadoDatos.fromJson(Map<String, dynamic> json) {
    return EstadoDatos(
      totalRegistrosDiarios: _toInt(json['total_registros_diarios']),
      ultimaFechaAsmaOficial: json['ultima_fecha_asma_oficial']?.toString(),
      ultimaFechaClima: json['ultima_fecha_clima']?.toString(),
      diasSinDatoOficialHoy: _toInt(json['dias_sin_dato_oficial_hoy']),
      ultimaSincronizacionClima:
          json['ultima_sincronizacion_clima']?.toString(),
      estadoUltimaSincronizacion:
          json['estado_ultima_sincronizacion']?.toString(),
      ultimaSincronizacionMinsa:
          json['ultima_sincronizacion_minsa']?.toString(),
      estadoUltimaSincronizacionMinsa:
          json['estado_ultima_sincronizacion_minsa']?.toString(),
    );
  }
}

class DashboardSummary {
  final String fechaReferencia;
  final String zonaHoraria;
  final String modeloActivo;
  final EstadoDatos estadoDatos;
  final DailyPredictionItem hoy;
  final DailyPredictionItem? manana;
  final WeeklyPredictionItem? semanaEpidemiologicaActual;
  final List<DailyPredictionItem> pronostico7Dias;
  final CondicionesAmbientales condicionesAmbientalesChiclayo;

  const DashboardSummary({
    required this.fechaReferencia,
    required this.zonaHoraria,
    required this.modeloActivo,
    required this.estadoDatos,
    required this.hoy,
    this.manana,
    this.semanaEpidemiologicaActual,
    required this.pronostico7Dias,
    required this.condicionesAmbientalesChiclayo,
  });

  factory DashboardSummary.fromJson(Map<String, dynamic> json) {
    final rawForecast = (json['pronostico_7_dias'] as List<dynamic>? ?? const []);
    return DashboardSummary(
      fechaReferencia: json['fecha_referencia']?.toString() ?? '',
      zonaHoraria: json['zona_horaria']?.toString() ?? 'America/Lima',
      modeloActivo: json['modelo_activo']?.toString() ??
          EpidemiologyConstants.officialModelLabel,
      estadoDatos: EstadoDatos.fromJson(_asMap(json['estado_datos'])),
      hoy: DailyPredictionItem.fromJson(_asMap(json['hoy'])),
      manana: json['manana'] != null
          ? DailyPredictionItem.fromJson(_asMap(json['manana']))
          : null,
      semanaEpidemiologicaActual: json['semana_epidemiologica_actual'] != null
          ? WeeklyPredictionItem.fromJson(
              _asMap(json['semana_epidemiologica_actual']),
            )
          : null,
      pronostico7Dias: rawForecast
          .map((item) => DailyPredictionItem.fromJson(_asMap(item)))
          .toList(),
      condicionesAmbientalesChiclayo: CondicionesAmbientales.fromJson(
        _asMap(json['condiciones_ambientales_chiclayo']),
      ),
    );
  }
}

class ShapFactor {
  final String variable;
  final String etiqueta;
  final String bloque;
  final double valorVariable;
  final double valorShap;
  final double impactoMultiplicativo;
  final double impactoPorcentual;
  final String direccion;

  const ShapFactor({
    required this.variable,
    required this.etiqueta,
    required this.bloque,
    required this.valorVariable,
    required this.valorShap,
    required this.impactoMultiplicativo,
    required this.impactoPorcentual,
    required this.direccion,
  });

  bool get incrementa =>
      valorShap >= 0 || direccion.toLowerCase().contains('incrementa');

  factory ShapFactor.fromJson(Map<String, dynamic> json) {
    return ShapFactor(
      variable: json['variable']?.toString() ?? '',
      etiqueta: json['etiqueta']?.toString() ?? '',
      bloque: json['bloque']?.toString() ?? '',
      valorVariable: _toDouble(json['valor_variable']),
      valorShap: _toDouble(json['valor_shap']),
      impactoMultiplicativo: _toDouble(json['impacto_multiplicativo'], 1.0),
      impactoPorcentual: _toDouble(json['impacto_porcentual']),
      direccion: json['direccion']?.toString() ?? '',
    );
  }
}

class ShapBlockSummary {
  final String bloque;
  final double shapLogNeto;
  final double shapLogAbs;
  final double participacionImportanciaPct;
  final double impactoMultiplicativoNeto;
  final double impactoPorcentualNeto;
  final int nVariables;

  const ShapBlockSummary({
    required this.bloque,
    required this.shapLogNeto,
    required this.shapLogAbs,
    required this.participacionImportanciaPct,
    required this.impactoMultiplicativoNeto,
    required this.impactoPorcentualNeto,
    required this.nVariables,
  });

  factory ShapBlockSummary.fromJson(Map<String, dynamic> json) {
    return ShapBlockSummary(
      bloque: json['bloque']?.toString() ?? '',
      shapLogNeto: _toDouble(json['shap_log_neto']),
      shapLogAbs: _toDouble(json['shap_log_abs']),
      participacionImportanciaPct:
          _toDouble(json['participacion_importancia_pct']),
      impactoMultiplicativoNeto:
          _toDouble(json['impacto_multiplicativo_neto'], 1.0),
      impactoPorcentualNeto: _toDouble(json['impacto_porcentual_neto']),
      nVariables: _toInt(json['n_variables']),
    );
  }
}

class ExplicacionShap {
  final String espacioShap;
  final double baseValue;
  final double baseValueCasos;
  final double prediccion;
  final double verificacionAditividadCasos;
  final List<ShapFactor> topFactores;
  final List<ShapBlockSummary> resumenBloques;

  const ExplicacionShap({
    required this.espacioShap,
    required this.baseValue,
    required this.baseValueCasos,
    required this.prediccion,
    required this.verificacionAditividadCasos,
    required this.topFactores,
    required this.resumenBloques,
  });

  factory ExplicacionShap.fromJson(Map<String, dynamic> json) {
    final rawFactors = (json['top_factores'] as List<dynamic>? ?? const []);
    final rawBlocks = (json['resumen_bloques'] as List<dynamic>? ?? const []);
    return ExplicacionShap(
      espacioShap: json['espacio_shap']?.toString() ?? 'log_margin',
      baseValue: _toDouble(json['base_value']),
      baseValueCasos: _toDouble(json['base_value_casos']),
      prediccion: _toDouble(json['prediccion']),
      verificacionAditividadCasos:
          _toDouble(json['verificacion_aditividad_casos']),
      topFactores: rawFactors
          .map((item) => ShapFactor.fromJson(_asMap(item)))
          .toList(),
      resumenBloques: rawBlocks
          .map((item) => ShapBlockSummary.fromJson(_asMap(item)))
          .toList(),
    );
  }
}

class ExplainResponse {
  final String escala;
  final String fechaObjetivo;
  final String modelo;
  final int? asmaReal;
  final double prediccion;
  final bool alertaActiva;
  final NivelRiesgo nivelRiesgo;
  final double corteCalibradoF1;
  final double umbralAlertaP75;
  final ModoInercia modoInercia;
  final int diasSinDatoOficial;
  final ExplicacionShap explicacion;

  const ExplainResponse({
    required this.escala,
    required this.fechaObjetivo,
    required this.modelo,
    this.asmaReal,
    required this.prediccion,
    required this.alertaActiva,
    required this.nivelRiesgo,
    required this.corteCalibradoF1,
    required this.umbralAlertaP75,
    required this.modoInercia,
    required this.diasSinDatoOficial,
    required this.explicacion,
  });

  factory ExplainResponse.fromJson(Map<String, dynamic> json) {
    final pred = _toDouble(json['prediccion']);
    final escala = json['escala']?.toString() ?? 'DIARIA';
    final isWeekly = escala.toUpperCase().contains('SEMANAL');
    final corte = _toDouble(
      json['corte_calibrado_f1'],
      isWeekly
          ? EpidemiologyConstants.corteCalibradoF1Semanal
          : EpidemiologyConstants.corteCalibradoF1Diario,
    );
    final p75 = _toDouble(
      json['umbral_alerta_p75'],
      isWeekly
          ? EpidemiologyConstants.umbralAlertaP75Semanal
          : EpidemiologyConstants.umbralAlertaP75Diario,
    );
    return ExplainResponse(
      escala: escala,
      fechaObjetivo: json['fecha_objetivo']?.toString() ?? '',
      modelo: json['modelo']?.toString() ??
          EpidemiologyConstants.officialModelLabel,
      asmaReal: _toNullableInt(json['asma_real']),
      prediccion: pred,
      alertaActiva: _toBool(json['alerta_activa']),
      nivelRiesgo: parseNivelRiesgo(
        json['nivel_riesgo']?.toString(),
        prediccion: pred,
        corteF1: corte,
        umbralP75: p75,
      ),
      corteCalibradoF1: corte,
      umbralAlertaP75: p75,
      modoInercia: parseModoInercia(json['modo_inercia']?.toString()),
      diasSinDatoOficial: _toInt(json['dias_sin_dato_oficial']),
      explicacion: ExplicacionShap.fromJson(_asMap(json['explicacion'])),
    );
  }
}

class ManualCaseRequest {
  final String fecha;
  final int asma;
  final bool allowOverrideOfficial;

  const ManualCaseRequest({
    required this.fecha,
    required this.asma,
    this.allowOverrideOfficial = false,
  });

  Map<String, dynamic> toJson() => {
        'fecha': fecha,
        'asma': asma,
        'allow_override_official': allowOverrideOfficial,
      };
}

class ManualCaseUpdatedItem {
  final String fecha;
  final int asma;
  final String? fuentePrevia;
  final String fuenteActual;

  const ManualCaseUpdatedItem({
    required this.fecha,
    required this.asma,
    this.fuentePrevia,
    required this.fuenteActual,
  });

  factory ManualCaseUpdatedItem.fromJson(Map<String, dynamic> json) {
    return ManualCaseUpdatedItem(
      fecha: json['fecha']?.toString() ?? '',
      asma: _toInt(json['asma']),
      fuentePrevia: json['fuente_previa']?.toString(),
      fuenteActual: json['fuente_actual']?.toString() ?? 'MANUAL_GERESA',
    );
  }
}

class ManualCasesResponse {
  final String estado;
  final int procesados;
  final String? fechaInicio;
  final String? fechaFin;
  final List<ManualCaseUpdatedItem> registrosActualizados;
  final String mensaje;

  const ManualCasesResponse({
    required this.estado,
    required this.procesados,
    this.fechaInicio,
    this.fechaFin,
    required this.registrosActualizados,
    required this.mensaje,
  });

  factory ManualCasesResponse.fromJson(Map<String, dynamic> json) {
    final rawList =
        (json['registros_actualizados'] as List<dynamic>? ?? const []);
    return ManualCasesResponse(
      estado: json['estado']?.toString() ?? 'ok',
      procesados: _toInt(json['procesados'], rawList.length),
      fechaInicio: json['fecha_inicio']?.toString(),
      fechaFin: json['fecha_fin']?.toString(),
      registrosActualizados: rawList
          .map((item) => ManualCaseUpdatedItem.fromJson(_asMap(item)))
          .toList(),
      mensaje: json['mensaje']?.toString() ?? '',
    );
  }
}
