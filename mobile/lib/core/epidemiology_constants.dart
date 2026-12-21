import 'package:flutter/material.dart';

class EpidemiologyConstants {
  EpidemiologyConstants._();

  static const String appTitle = 'Alerta Asma Chiclayo';
  static const String officialModelLabel = 'LightGBM Poisson — Doble Escala';
  static const String institutionalSubtitle =
      'GERESA Lambayeque · Vigilancia J45–J46';

  static const double corteCalibradoF1Diario = 9.8008;
  static const double umbralAlertaP75Diario = 11.0;

  static const double corteCalibradoF1Semanal = 72.2816;
  static const double umbralAlertaP75Semanal = 73.0;

  static const double omsPm25Limite24h = 15.0;

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://asma-chiclayo-backend-5knzpm.runkiri.cloud',
  );
}

enum NivelRiesgo {
  bajo,
  moderado,
  alertaCalibrada,
  alertaAltaP75,
}

extension NivelRiesgoX on NivelRiesgo {
  String get apiValue {
    switch (this) {
      case NivelRiesgo.bajo:
        return 'BAJO';
      case NivelRiesgo.moderado:
        return 'MODERADO';
      case NivelRiesgo.alertaCalibrada:
        return 'ALERTA_CALIBRADA';
      case NivelRiesgo.alertaAltaP75:
        return 'ALERTA_ALTA_P75';
    }
  }

  String get label {
    switch (this) {
      case NivelRiesgo.bajo:
        return 'Riesgo Bajo';
      case NivelRiesgo.moderado:
        return 'Riesgo Moderado';
      case NivelRiesgo.alertaCalibrada:
        return 'Alerta Preventiva';
      case NivelRiesgo.alertaAltaP75:
        return 'Alerta Crítica';
    }
  }

  String get shortLabel {
    switch (this) {
      case NivelRiesgo.bajo:
        return 'BAJO';
      case NivelRiesgo.moderado:
        return 'MODERADO';
      case NivelRiesgo.alertaCalibrada:
        return 'PREVENTIVA';
      case NivelRiesgo.alertaAltaP75:
        return 'CRÍTICA';
    }
  }

  String get clinicalGuidance {
    switch (this) {
      case NivelRiesgo.bajo:
        return 'Demanda dentro del rango habitual esperado.';
      case NivelRiesgo.moderado:
        return 'Vigilancia activa por acercamiento al umbral preventivo.';
      case NivelRiesgo.alertaCalibrada:
        return 'Supera el umbral de alerta preventiva: reforzar preparación asistencial.';
      case NivelRiesgo.alertaAltaP75:
        return 'Supera el umbral crítico histórico: activar plan de contingencia en Chiclayo.';
    }
  }

  Color get color {
    switch (this) {
      case NivelRiesgo.bajo:
        return const Color(0xFF15803D);
      case NivelRiesgo.moderado:
        return const Color(0xFFD97706);
      case NivelRiesgo.alertaCalibrada:
        return const Color(0xFFEA580C);
      case NivelRiesgo.alertaAltaP75:
        return const Color(0xFFDC2626);
    }
  }

  Color get softBackground => color.withValues(alpha: 0.12);
  Color get borderColor => color.withValues(alpha: 0.35);

  bool get isAlert =>
      this == NivelRiesgo.alertaCalibrada ||
      this == NivelRiesgo.alertaAltaP75;
}

NivelRiesgo parseNivelRiesgo(
  String? raw, {
  double? prediccion,
  double? corteF1,
  double? umbralP75,
}) {
  switch ((raw ?? '').trim().toUpperCase()) {
    case 'BAJO':
      return NivelRiesgo.bajo;
    case 'MODERADO':
      return NivelRiesgo.moderado;
    case 'ALERTA_CALIBRADA':
      return NivelRiesgo.alertaCalibrada;
    case 'ALERTA_ALTA_P75':
      return NivelRiesgo.alertaAltaP75;
  }
  if (prediccion != null && corteF1 != null && umbralP75 != null) {
    return classifyNivelRiesgo(
      prediccion,
      corteF1: corteF1,
      umbralP75: umbralP75,
    );
  }
  return NivelRiesgo.bajo;
}

NivelRiesgo classifyNivelRiesgo(
  double prediccion, {
  required double corteF1,
  required double umbralP75,
}) {
  if (prediccion >= umbralP75) {
    return NivelRiesgo.alertaAltaP75;
  }
  if (prediccion >= corteF1) {
    return NivelRiesgo.alertaCalibrada;
  }
  if (prediccion >= corteF1 * 0.80) {
    return NivelRiesgo.moderado;
  }
  return NivelRiesgo.bajo;
}

enum ModoInercia {
  real,
  mixto,
  recursivo,
}

extension ModoInerciaX on ModoInercia {
  String get apiValue {
    switch (this) {
      case ModoInercia.real:
        return 'REAL';
      case ModoInercia.mixto:
        return 'MIXTO';
      case ModoInercia.recursivo:
        return 'RECURSIVO';
    }
  }

  Color get color {
    switch (this) {
      case ModoInercia.real:
        return const Color(0xFF0F766E);
      case ModoInercia.mixto:
        return const Color(0xFFD97706);
      case ModoInercia.recursivo:
        return const Color(0xFF7C3AED);
    }
  }

  String shortLabel(int diasSinDatoOficial) {
    switch (this) {
      case ModoInercia.real:
        return 'Al día';
      case ModoInercia.mixto:
        return 'Combinada ($diasSinDatoOficial d)';
      case ModoInercia.recursivo:
        return 'Proyectada ($diasSinDatoOficial d)';
    }
  }

  String fullLabel(int diasSinDatoOficial) {
    switch (this) {
      case ModoInercia.real:
        return 'Datos oficiales al día';
      case ModoInercia.mixto:
        return 'Estimación combinada · $diasSinDatoOficial d sin reporte';
      case ModoInercia.recursivo:
        return 'Estimación proyectada · $diasSinDatoOficial d sin reporte';
    }
  }

  String describe(int diasSinDatoOficial) {
    switch (this) {
      case ModoInercia.real:
        return 'Basado en reportes oficiales recientes de MINSA/GERESA.';
      case ModoInercia.mixto:
        return 'Combina reportes oficiales recientes con proyecciones ($diasSinDatoOficial días pendientes).';
      case ModoInercia.recursivo:
        return 'Sin cierre oficial reciente ($diasSinDatoOficial días); proyecta la tendencia con clima y calidad del aire.';
    }
  }
}

ModoInercia parseModoInercia(String? raw) {
  switch ((raw ?? '').trim().toUpperCase()) {
    case 'REAL':
      return ModoInercia.real;
    case 'MIXTO':
      return ModoInercia.mixto;
    case 'RECURSIVO':
    default:
      return ModoInercia.recursivo;
  }
}
