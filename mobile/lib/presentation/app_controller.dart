import 'package:flutter/foundation.dart';

import '../core/epidemiology_constants.dart';
import '../core/notification_service.dart';
import '../core/settings_storage.dart';
import '../data/api_models.dart';
import '../data/asma_api_client.dart';

class AppController extends ChangeNotifier {
  final AsmaApiDataSource apiClient;
  final SettingsStorage settingsStorage;
  final AlertNotifier notifier;

  AppController({
    required this.apiClient,
    SettingsStorage? settingsStorage,
    AlertNotifier? notifier,
  })  : settingsStorage = settingsStorage ?? SettingsStorage(),
        notifier = notifier ?? LocalNotificationService();

  bool initializing = true;
  bool loadingData = false;
  bool checkingHealth = false;
  bool submittingManual = false;
  bool explainLoading = false;

  bool autoNotifyOnAlert = true;

  String? dataError;
  String? healthError;
  String? explainError;

  HealthResponse? health;
  DashboardSummary? summary;
  DailyPredictionsResponse? dailyPredictions;
  WeeklyPredictionsResponse? weeklyPredictions;
  ExplainResponse? explainData;

  String explainScale = 'DIARIA';
  String? explainDate;

  String? _lastAutoNotifiedSignature;

  Future<void> initialize() async {
    initializing = true;
    notifyListeners();

    try {
      autoNotifyOnAlert = await settingsStorage.loadAutoNotifyOnAlert();
      await notifier.initialize();
    } catch (_) {
      // Fallback safely to defaults if local storage fails during startup.
    }

    await refreshAll(triggerAutoNotification: false);
    initializing = false;
    notifyListeners();
  }

  Future<void> refreshAll({bool triggerAutoNotification = true}) async {
    loadingData = true;
    dataError = null;
    notifyListeners();

    try {
      final results = await Future.wait<dynamic>([
        apiClient.fetchDashboardSummary(),
        apiClient.fetchDailyPredictions(days: 7),
        apiClient.fetchWeeklyPredictions(weeks: 12),
      ]);

      summary = results[0] as DashboardSummary;
      dailyPredictions = results[1] as DailyPredictionsResponse;
      weeklyPredictions = results[2] as WeeklyPredictionsResponse;

      try {
        health = await apiClient.fetchHealth();
        healthError = null;
      } catch (err) {
        healthError = err.toString();
      }

      _syncDefaultExplainDate();
      await loadExplain();

      if (triggerAutoNotification && autoNotifyOnAlert) {
        await _maybeNotifyActiveAlert();
      }
    } catch (err) {
      dataError = err.toString();
    } finally {
      loadingData = false;
      notifyListeners();
    }
  }

  void _syncDefaultExplainDate() {
    if (explainScale == 'SEMANAL_WSUN') {
      final available = availableWeeklyExplainDates;
      if (explainDate == null || !available.contains(explainDate)) {
        explainDate = summary?.semanaEpidemiologicaActual?.fechaDomingo ??
            (available.isNotEmpty ? available.first : null);
      }
    } else {
      final available = availableDailyExplainDates;
      if (explainDate == null || !available.contains(explainDate)) {
        explainDate = summary?.hoy.fecha ??
            (available.isNotEmpty ? available.first : null);
      }
    }
  }

  List<String> get availableDailyExplainDates {
    final items = dailyPredictions?.predicciones ?? summary?.pronostico7Dias ?? [];
    final dates = items.map((e) => e.fecha).where((e) => e.isNotEmpty).toList();
    final ref = summary?.hoy.fecha;
    if (ref != null && ref.isNotEmpty && !dates.contains(ref)) {
      dates.insert(0, ref);
    }
    return dates;
  }

  List<String> get availableWeeklyExplainDates {
    final items = weeklyPredictions?.predicciones ?? const <WeeklyPredictionItem>[];
    final dates =
        items.map((e) => e.fechaDomingo).where((e) => e.isNotEmpty).toList();
    final current = summary?.semanaEpidemiologicaActual?.fechaDomingo;
    if (current != null && current.isNotEmpty && !dates.contains(current)) {
      dates.add(current);
    }
    return dates.reversed.toList();
  }

  Future<void> setExplainScale(String scale) async {
    if (explainScale == scale && explainData != null) return;
    explainScale = scale;
    explainDate = null;
    _syncDefaultExplainDate();
    notifyListeners();
    await loadExplain();
  }

  Future<void> setExplainDate(String date) async {
    explainDate = date;
    notifyListeners();
    await loadExplain();
  }

  Future<void> loadExplain() async {
    final target = explainDate;
    if (target == null || target.isEmpty) return;

    explainLoading = true;
    explainError = null;
    notifyListeners();

    try {
      if (explainScale == 'SEMANAL_WSUN') {
        explainData = await apiClient.fetchWeeklyExplain(target, topN: 8);
      } else {
        explainData = await apiClient.fetchDailyExplain(target, topN: 8);
      }
    } catch (err) {
      explainError = err.toString();
    } finally {
      explainLoading = false;
      notifyListeners();
    }
  }

  Future<HealthResponse?> checkServiceHealth() async {
    checkingHealth = true;
    healthError = null;
    notifyListeners();

    try {
      final result = await apiClient.fetchHealth();
      health = result;
      healthError = null;
      return result;
    } catch (err) {
      healthError = err.toString();
      return null;
    } finally {
      checkingHealth = false;
      notifyListeners();
    }
  }

  Future<void> setAutoNotifyOnAlert(bool enabled) async {
    autoNotifyOnAlert = enabled;
    await settingsStorage.saveAutoNotifyOnAlert(enabled);
    if (enabled) {
      await notifier.requestPermissionIfNeeded();
    }
    notifyListeners();
  }

  Future<ManualCasesResponse> submitManualCase(
    ManualCaseRequest request,
  ) async {
    submittingManual = true;
    notifyListeners();

    try {
      final response = await apiClient.submitManualCase(request);
      await refreshAll(triggerAutoNotification: false);
      return response;
    } finally {
      submittingManual = false;
      notifyListeners();
    }
  }

  Future<void> triggerAlertNotificationNow() async {
    await notifier.requestPermissionIfNeeded();
    final current = summary;
    if (current == null) {
      await notifier.showEpidemicAlert(
        title: 'Alerta Asma Chiclayo (Prueba local)',
        body:
            'Canal de vigilancia activo para notificaciones epidemiológicas LightGBM Poisson.',
      );
      return;
    }

    final hoy = current.hoy;
    final body =
        'Hoy (${hoy.fecha}): ${hoy.prediccion.toStringAsFixed(1)} casos estimados '
        '(${hoy.nivelRiesgo.label}). Alerta preventiva: ${hoy.corteCalibradoF1.toStringAsFixed(1)}.';
    await notifier.showEpidemicAlert(
      title: hoy.alertaActiva
          ? '⚠️ Alerta Epidemiológica — Asma Chiclayo'
          : 'Vigilancia Activa — Asma Chiclayo',
      body: body,
    );
  }

  Future<void> _maybeNotifyActiveAlert() async {
    final current = summary;
    if (current == null) return;

    final hoy = current.hoy;
    final manana = current.manana;
    final semanal = current.semanaEpidemiologicaActual;

    final anyActive = hoy.alertaActiva ||
        (manana?.alertaActiva ?? false) ||
        (semanal?.alertaActiva ?? false);
    if (!anyActive) return;

    final signature =
        '${hoy.fecha}:${hoy.prediccion.toStringAsFixed(1)}:${manana?.prediccion.toStringAsFixed(1)}:${semanal?.prediccion.toStringAsFixed(1)}';
    if (signature == _lastAutoNotifiedSignature) return;
    _lastAutoNotifiedSignature = signature;

    final String targetDesc;
    if (hoy.alertaActiva) {
      targetDesc =
          'Hoy (${hoy.fecha}): ${hoy.prediccion.toStringAsFixed(1)} casos (${hoy.nivelRiesgo.shortLabel})';
    } else if (manana != null && manana.alertaActiva) {
      targetDesc =
          'Mañana (${manana.fecha}): ${manana.prediccion.toStringAsFixed(1)} casos (${manana.nivelRiesgo.shortLabel})';
    } else {
      targetDesc =
          'Semana ${semanal?.labelSemana ?? ''}: ${semanal?.prediccion.toStringAsFixed(1) ?? ''} casos';
    }

    await notifier.showEpidemicAlert(
      title: '⚠️ Alerta Epidemiológica Asma (J45–J46)',
      body: 'Chiclayo · $targetDesc. Revise el panel para acciones preventivas.',
      id: 1002,
    );
  }
}
