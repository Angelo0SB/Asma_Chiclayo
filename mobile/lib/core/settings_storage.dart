import 'package:shared_preferences/shared_preferences.dart';

class SettingsStorage {
  static const String _keyAutoNotify = 'auto_notify_on_alert';

  Future<bool> loadAutoNotifyOnAlert() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_keyAutoNotify) ?? true;
  }

  Future<void> saveAutoNotifyOnAlert(bool enabled) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_keyAutoNotify, enabled);
  }
}
