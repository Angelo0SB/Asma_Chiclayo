import 'package:flutter_local_notifications/flutter_local_notifications.dart';

abstract class AlertNotifier {
  Future<void> initialize();
  Future<bool> requestPermissionIfNeeded();
  Future<void> showEpidemicAlert({
    required String title,
    required String body,
    int id = 1001,
  });
}

class LocalNotificationService implements AlertNotifier {
  static const String _channelId = 'alerta_asma_chiclayo_v1';
  static const String _channelName = 'Alertas Epidemiológicas Asma Chiclayo';
  static const String _channelDesc =
      'Alertas locales cuando la estimación supera el umbral preventivo o crítico de emergencias por asma.';

  final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();
  bool _initialized = false;

  @override
  Future<void> initialize() async {
    if (_initialized) return;
    const androidSettings = AndroidInitializationSettings('@mipmap/ic_launcher');
    const initSettings = InitializationSettings(android: androidSettings);
    await _plugin.initialize(settings: initSettings);
    _initialized = true;
  }

  @override
  Future<bool> requestPermissionIfNeeded() async {
    await initialize();
    try {
      final androidPlugin = _plugin.resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin>();
      final granted = await androidPlugin?.requestNotificationsPermission();
      return granted ?? true;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<void> showEpidemicAlert({
    required String title,
    required String body,
    int id = 1001,
  }) async {
    await initialize();
    const androidDetails = AndroidNotificationDetails(
      _channelId,
      _channelName,
      channelDescription: _channelDesc,
      importance: Importance.high,
      priority: Priority.high,
      ticker: 'Alerta epidemiológica Asma Chiclayo',
    );
    const details = NotificationDetails(android: androidDetails);
    await _plugin.show(
      id: id,
      title: title,
      body: body,
      notificationDetails: details,
    );
  }
}
