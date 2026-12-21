import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:asma_chiclayo_mobile/core/epidemiology_constants.dart';
import 'package:asma_chiclayo_mobile/core/notification_service.dart';
import 'package:asma_chiclayo_mobile/data/api_models.dart';
import 'package:asma_chiclayo_mobile/data/asma_api_client.dart';
import 'package:asma_chiclayo_mobile/main.dart';
import 'package:asma_chiclayo_mobile/presentation/app_controller.dart';
import 'package:asma_chiclayo_mobile/presentation/screens/alerts_home_tab.dart';
import 'package:asma_chiclayo_mobile/presentation/screens/registry_settings_tab.dart';
import 'package:asma_chiclayo_mobile/presentation/screens/shap_factors_tab.dart';

class FakeAlertNotifier implements AlertNotifier {
  int shownCount = 0;
  String? lastTitle;
  String? lastBody;

  @override
  Future<void> initialize() async {}

  @override
  Future<bool> requestPermissionIfNeeded() async => true;

  @override
  Future<void> showEpidemicAlert({
    required String title,
    required String body,
    int id = 1001,
  }) async {
    shownCount += 1;
    lastTitle = title;
    lastBody = body;
  }
}

class MockAsmaApiClient implements AsmaApiDataSource {
  bool throwConflictOnManual = false;
  int manualSubmitCount = 0;

  @override
  Future<HealthResponse> fetchHealth() async =>
      HealthResponse.fromJson(_sampleHealthJson);

  @override
  Future<DashboardSummary> fetchDashboardSummary() async =>
      DashboardSummary.fromJson(_sampleDashboardJson);

  @override
  Future<DailyPredictionsResponse> fetchDailyPredictions({int days = 7}) async =>
      DailyPredictionsResponse.fromJson(_sampleDailyPredictionsJson);

  @override
  Future<WeeklyPredictionsResponse> fetchWeeklyPredictions({
    int weeks = 12,
  }) async =>
      WeeklyPredictionsResponse.fromJson(_sampleWeeklyPredictionsJson);

  @override
  Future<ExplainResponse> fetchDailyExplain(
    String fecha, {
    int topN = 8,
  }) async =>
      ExplainResponse.fromJson(_sampleExplainJson);

  @override
  Future<ExplainResponse> fetchWeeklyExplain(
    String fechaDomingo, {
    int topN = 8,
  }) async {
    final copy = Map<String, dynamic>.from(_sampleExplainJson);
    copy['escala'] = 'SEMANAL_WSUN';
    copy['fecha_objetivo'] = fechaDomingo;
    copy['corte_calibrado_f1'] = 72.2816;
    copy['umbral_alerta_p75'] = 73.0;
    return ExplainResponse.fromJson(copy);
  }

  @override
  Future<ManualCasesResponse> submitManualCase(
    ManualCaseRequest request,
  ) async {
    manualSubmitCount += 1;
    if (throwConflictOnManual && !request.allowOverrideOfficial) {
      throw const ApiClientException(
        'La fecha ya cuenta con dato oficial MINSA_OFICIAL.',
        statusCode: 409,
        isConflict: true,
      );
    }
    return ManualCasesResponse.fromJson({
      'estado': 'ok',
      'procesados': 1,
      'fecha_inicio': request.fecha,
      'fecha_fin': request.fecha,
      'registros_actualizados': [
        {
          'fecha': request.fecha,
          'asma': request.asma,
          'fuente_previa': 'PENDIENTE',
          'fuente_actual': 'MANUAL_GERESA',
        },
      ],
      'mensaje': 'Registro guardado correctamente para ${request.fecha}.',
    });
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Contrato JSON y lógica epidemiológica', () {
    test('parsea respuestas reales de API 1 a 1 sin pérdida de campos', () {
      final health = HealthResponse.fromJson(_sampleHealthJson);
      expect(health.isOperativo, isTrue);
      expect(health.baseDatos.registrosDiariosCargados, 3644);
      expect(health.modelosActivos.escalaDiaria?.nFeatures, 109);
      expect(health.modelosActivos.escalaSemanal?.nFeatures, 48);

      final summary = DashboardSummary.fromJson(_sampleDashboardJson);
      expect(summary.hoy.nivelRiesgo, NivelRiesgo.alertaCalibrada);
      expect(summary.hoy.modoInercia, ModoInercia.mixto);
      expect(summary.hoy.diasSinDatoOficial, 4);
      expect(summary.condicionesAmbientalesChiclayo.unidadHumedad, 'g/kg');
      expect(summary.condicionesAmbientalesChiclayo.pm25SuperaOms15, isTrue);

      final explain = ExplainResponse.fromJson(_sampleExplainJson);
      expect(explain.explicacion.topFactores.length, 2);
      expect(explain.explicacion.resumenBloques.length, 4);
      expect(explain.explicacion.topFactores.first.incrementa, isTrue);
    });

    test('clasifica semáforo de 4 niveles en escala diaria y semanal', () {
      expect(
        classifyNivelRiesgo(
          5.0,
          corteF1: EpidemiologyConstants.corteCalibradoF1Diario,
          umbralP75: EpidemiologyConstants.umbralAlertaP75Diario,
        ),
        NivelRiesgo.bajo,
      );
      expect(
        classifyNivelRiesgo(
          8.5,
          corteF1: EpidemiologyConstants.corteCalibradoF1Diario,
          umbralP75: EpidemiologyConstants.umbralAlertaP75Diario,
        ),
        NivelRiesgo.moderado,
      );
      expect(
        classifyNivelRiesgo(
          10.2,
          corteF1: EpidemiologyConstants.corteCalibradoF1Diario,
          umbralP75: EpidemiologyConstants.umbralAlertaP75Diario,
        ),
        NivelRiesgo.alertaCalibrada,
      );
      expect(
        classifyNivelRiesgo(
          74.0,
          corteF1: EpidemiologyConstants.corteCalibradoF1Semanal,
          umbralP75: EpidemiologyConstants.umbralAlertaP75Semanal,
        ),
        NivelRiesgo.alertaAltaP75,
      );
    });

    test('usa endpoint HTTPS oficial de producción por defecto', () {
      expect(
        EpidemiologyConstants.apiBaseUrl,
        'https://asma-chiclayo-backend-5knzpm.runkiri.cloud',
      );
      expect(EpidemiologyConstants.apiBaseUrl.startsWith('https://'), isTrue);
    });
  });

  group('Interfaz de usuario y navegación (4 pestañas)', () {
    setUp(() {
      SharedPreferences.setMockInitialValues({});
    });

    testWidgets('renderiza las 4 pestañas, SHAP, alerta local y conflicto HTTP 409',
        (tester) async {
      final mockApi = MockAsmaApiClient();
      final fakeNotifier = FakeAlertNotifier();
      final controller = AppController(
        apiClient: mockApi,
        notifier: fakeNotifier,
      );

      await controller.initialize();
      await tester.pumpWidget(AsmaChiclayoApp(controller: controller));
      await tester.pumpAndSettle();

      // Pestaña 1: Inicio / Alertas
      expect(find.text('LightGBM Poisson — Doble Escala'), findsOneWidget);
      expect(find.text('10.3'), findsOneWidget);
      expect(find.text('Alerta Preventiva'), findsWidgets);
      expect(find.textContaining('America/Lima'), findsNothing);
      expect(find.textContaining('RECURSIVO'), findsNothing);
      expect(find.textContaining('Corte F1'), findsNothing);
      final homeScrollable = find.descendant(
        of: find.byType(AlertsHomeTab),
        matching: find.byType(Scrollable),
      );
      await tester.scrollUntilVisible(
        find.text('13.42 g/kg'),
        300,
        scrollable: homeScrollable.first,
      );
      expect(find.text('13.42 g/kg'), findsOneWidget);

      // Navegar a Pestaña 2: Pronóstico
      await tester.tap(find.text('Pronóstico'));
      await tester.pumpAndSettle();
      expect(find.text('Pronóstico Epidemiológico'), findsOneWidget);
      expect(find.text('12 Semanas (Semanal)'), findsOneWidget);

      await tester.tap(find.text('12 Semanas (Semanal)'));
      await tester.pumpAndSettle();
      expect(find.textContaining('SE 50'), findsWidgets);

      // Navegar a Pestaña 3: Factores
      await tester.tap(find.text('Factores'));
      await tester.pumpAndSettle();
      expect(find.text('Factores que Explican el Riesgo'), findsOneWidget);
      expect(find.textContaining('TreeSHAP'), findsNothing);
      expect(find.textContaining('tesis'), findsNothing);
      expect(find.text('PM2.5 promedio diario'), findsOneWidget);
      final shapScrollable = find.descendant(
        of: find.byType(ShapFactorsTab),
        matching: find.byType(Scrollable),
      );
      await tester.scrollUntilVisible(
        find.text('Resumen por Dimensión de Riesgo'),
        300,
        scrollable: shapScrollable.first,
      );
      expect(find.text('Inercia epidemiológica'), findsOneWidget);

      // Navegar a Pestaña 4: Registro y Ajustes
      await tester.tap(find.text('Registro'));
      await tester.pumpAndSettle();
      expect(find.text('Registro Rápido de Casos (GERESA)'), findsOneWidget);
      expect(find.text('Estado del Servicio y Sincronización'), findsOneWidget);
      expect(find.textContaining('10.0.2.2'), findsNothing);
      expect(find.textContaining('127.0.0.1'), findsNothing);
      expect(find.textContaining('URL base'), findsNothing);
      expect(find.textContaining('adb reverse'), findsNothing);

      // Probar conflicto HTTP 409 en formulario manual
      mockApi.throwConflictOnManual = true;
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Casos de emergencia por asma (J45–J46)'),
        '7',
      );
      await tester.tap(find.text('Registrar casos'));
      await tester.pumpAndSettle();
      expect(
        find.text('La fecha ya cuenta con dato oficial MINSA_OFICIAL.'),
        findsOneWidget,
      );
      expect(
        find.text('Confirmar sobrescritura oficial y reintentar'),
        findsOneWidget,
      );

      // Verificar servicio operativo
      final settingsScrollable = find.descendant(
        of: find.byType(RegistrySettingsTab),
        matching: find.byType(Scrollable),
      );
      final verifyBtn = find.text('Verificar servicio');
      await tester.scrollUntilVisible(
        verifyBtn,
        300,
        scrollable: settingsScrollable.first,
      );
      await tester.ensureVisible(verifyBtn);
      await tester.pumpAndSettle();
      await tester.tap(verifyBtn);
      await tester.pumpAndSettle();
      expect(
        find.textContaining('Servicio operativo · 3644 registros'),
        findsOneWidget,
      );

      // Probar botón de notificación local
      final notifyBtn = find.text('Enviar notificación de prueba');
      await tester.scrollUntilVisible(
        notifyBtn,
        300,
        scrollable: settingsScrollable.first,
      );
      await tester.ensureVisible(notifyBtn);
      await tester.pumpAndSettle();
      await tester.tap(notifyBtn);
      await tester.pumpAndSettle();
      expect(fakeNotifier.shownCount, greaterThanOrEqualTo(1));
    });
  });
}

const Map<String, dynamic> _sampleHealthJson = {
  'estado': 'operativo',
  'servicio': 'Sistema Predictivo Asma Chiclayo API',
  'version': '1.0.0',
  'zona_horaria': 'America/Lima',
  'timestamp': '2026-12-09T20:00:00-05:00',
  'base_datos': {
    'motor': 'MariaDB 10.6',
    'conectado': true,
    'version': '10.6.20',
    'registros_diarios_cargados': 3644,
    'rango_fechas': {
      'fecha_min': '2017-01-01',
      'fecha_max': '2026-12-16',
    },
  },
  'modelos_activos': {
    'cargados': true,
    'arquitectura': 'LightGBM Poisson (Doble Escala)',
    'escala_diaria': {
      'activo': true,
      'archivo': 'modelo_lightgbm_poisson_diario.pkl',
      'n_features': 109,
      'corte_calibrado_f1': 9.8008,
      'umbral_alerta_p75': 11.0,
    },
    'escala_semanal': {
      'activo': true,
      'archivo': 'modelo_lightgbm_poisson_semanal.pkl',
      'n_features': 48,
      'corte_calibrado_f1': 72.2816,
      'umbral_alerta_p75': 73.0,
    },
  },
};

const Map<String, dynamic> _sampleDailyItemJson = {
  'fecha': '2026-12-09',
  'prediccion': 10.3,
  'asma_real': null,
  'alerta_activa': true,
  'nivel_riesgo': 'ALERTA_CALIBRADA',
  'corte_calibrado_f1': 9.8008,
  'umbral_alerta_p75': 11.0,
  'modo_inercia': 'MIXTO',
  'dias_sin_dato_oficial': 4,
  'fuente_asma': 'PENDIENTE',
  'fuente_clima': 'OPEN_METEO_FORECAST',
  'pm25_mean': 17.8,
  'so2_mean': 2.1,
  'temp_mean': 22.6,
  'dtr': 8.4,
  'humedad_mean': 13.42,
};

const Map<String, dynamic> _sampleWeeklyItemJson = {
  'fecha_domingo': '2026-12-13',
  'semana_iso': 50,
  'anio_iso': 2026,
  'prediccion': 69.5,
  'asma_real_semanal': 21,
  'asma_dias_observados': 3,
  'alerta_activa': false,
  'nivel_riesgo': 'MODERADO',
  'corte_calibrado_f1': 72.2816,
  'umbral_alerta_p75': 73.0,
  'modo_inercia': 'MIXTO',
  'dias_sin_dato_oficial': 4,
  'pm25_mean': 16.4,
  'pm25_max': 18.9,
  'so2_mean': 2.0,
  'temp_mean': 22.8,
  'dtr': 8.1,
  'humedad_mean': 13.5,
};

const Map<String, dynamic> _sampleDashboardJson = {
  'fecha_referencia': '2026-12-09',
  'zona_horaria': 'America/Lima',
  'modelo_activo': 'LightGBM Poisson — Doble Escala',
  'estado_datos': {
    'total_registros_diarios': 3644,
    'ultima_fecha_asma_oficial': '2026-12-05',
    'ultima_fecha_clima': '2026-12-16',
    'dias_sin_dato_oficial_hoy': 4,
    'ultima_sincronizacion_clima': '2026-12-09T06:00:00-05:00',
    'estado_ultima_sincronizacion': 'EXITOSO',
    'ultima_sincronizacion_minsa': '2026-12-09T03:00:00-05:00',
    'estado_ultima_sincronizacion_minsa': 'EXITOSO',
  },
  'hoy': _sampleDailyItemJson,
  'manana': {
    'fecha': '2026-12-10',
    'prediccion': 8.9,
    'asma_real': null,
    'alerta_activa': false,
    'nivel_riesgo': 'MODERADO',
    'corte_calibrado_f1': 9.8008,
    'umbral_alerta_p75': 11.0,
    'modo_inercia': 'RECURSIVO',
    'dias_sin_dato_oficial': 5,
    'fuente_asma': 'PENDIENTE',
    'fuente_clima': 'OPEN_METEO_FORECAST',
    'pm25_mean': 14.5,
    'so2_mean': 1.9,
    'temp_mean': 22.4,
    'dtr': 7.9,
    'humedad_mean': 13.1,
  },
  'semana_epidemiologica_actual': _sampleWeeklyItemJson,
  'pronostico_7_dias': [_sampleDailyItemJson],
  'condiciones_ambientales_chiclayo': {
    'fecha': '2026-12-09',
    'pm25_mean': 17.8,
    'pm25_max': 22.4,
    'pm25_min': 12.1,
    'pm25_supera_oms_15': true,
    'limite_oms_pm25_24h': 15.0,
    'so2_mean': 2.1,
    'so2_max': 3.2,
    'so2_min': 1.4,
    'temp_mean': 22.6,
    'temp_max': 27.1,
    'temp_min': 18.7,
    'dtr': 8.4,
    'humedad_mean': 13.42,
    'humedad_max': 14.9,
    'humedad_min': 11.8,
    'unidad_humedad': 'g/kg',
    'fuente_clima': 'OPEN_METEO_FORECAST',
  },
};

const Map<String, dynamic> _sampleDailyPredictionsJson = {
  'modelo': 'LightGBM Poisson — Doble Escala',
  'escala': 'DIARIA',
  'corte_calibrado_f1': 9.8008,
  'umbral_alerta_p75': 11.0,
  'fecha_inicio': '2026-12-09',
  'fecha_fin': '2026-12-15',
  'total_dias': 1,
  'predicciones': [_sampleDailyItemJson],
};

const Map<String, dynamic> _sampleWeeklyPredictionsJson = {
  'modelo': 'LightGBM Poisson — Doble Escala',
  'escala': 'SEMANAL_WSUN',
  'corte_calibrado_f1': 72.2816,
  'umbral_alerta_p75': 73.0,
  'total_semanas': 1,
  'predicciones': [_sampleWeeklyItemJson],
};

const Map<String, dynamic> _sampleExplainJson = {
  'escala': 'DIARIA',
  'fecha_objetivo': '2026-12-09',
  'modelo': 'LightGBM Poisson — Doble Escala',
  'asma_real': null,
  'prediccion': 10.3,
  'alerta_activa': true,
  'nivel_riesgo': 'ALERTA_CALIBRADA',
  'corte_calibrado_f1': 9.8008,
  'umbral_alerta_p75': 11.0,
  'modo_inercia': 'MIXTO',
  'dias_sin_dato_oficial': 4,
  'explicacion': {
    'espacio_shap': 'log_margin',
    'base_value': 1.95,
    'base_value_casos': 7.03,
    'prediccion': 10.3,
    'verificacion_aditividad_casos': 10.3,
    'top_factores': [
      {
        'variable': 'PM25_mean',
        'etiqueta': 'PM2.5 promedio diario',
        'bloque': 'Contaminantes atmosféricos',
        'valor_variable': 17.8,
        'valor_shap': 0.21,
        'impacto_multiplicativo': 1.2337,
        'impacto_porcentual': 23.37,
        'direccion': 'Incrementa riesgo',
      },
      {
        'variable': 'Humedad_mean',
        'etiqueta': 'Humedad específica (g/kg)',
        'bloque': 'Meteorología',
        'valor_variable': 13.42,
        'valor_shap': -0.08,
        'impacto_multiplicativo': 0.9231,
        'impacto_porcentual': -7.69,
        'direccion': 'Reduce riesgo',
      },
    ],
    'resumen_bloques': [
      {
        'bloque': 'Inercia epidemiológica',
        'shap_log_neto': 0.14,
        'shap_log_abs': 0.28,
        'participacion_importancia_pct': 45.0,
        'impacto_multiplicativo_neto': 1.15,
        'impacto_porcentual_neto': 15.03,
        'n_variables': 24,
      },
      {
        'bloque': 'Contaminantes atmosféricos',
        'shap_log_neto': 0.21,
        'shap_log_abs': 0.24,
        'participacion_importancia_pct': 30.0,
        'impacto_multiplicativo_neto': 1.2337,
        'impacto_porcentual_neto': 23.37,
        'n_variables': 25,
      },
      {
        'bloque': 'Meteorología',
        'shap_log_neto': -0.08,
        'shap_log_abs': 0.12,
        'participacion_importancia_pct': 15.0,
        'impacto_multiplicativo_neto': 0.9231,
        'impacto_porcentual_neto': -7.69,
        'n_variables': 45,
      },
      {
        'bloque': 'Calendario',
        'shap_log_neto': 0.02,
        'shap_log_abs': 0.05,
        'participacion_importancia_pct': 10.0,
        'impacto_multiplicativo_neto': 1.0202,
        'impacto_porcentual_neto': 2.02,
        'n_variables': 15,
      },
    ],
  },
};
