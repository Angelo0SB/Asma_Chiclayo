import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';

class AppFormatters {
  AppFormatters._();

  static bool _localeInitialized = false;

  static Future<void> ensureLocaleInitialized() async {
    if (_localeInitialized) return;
    await initializeDateFormatting('es_PE');
    _localeInitialized = true;
  }

  static DateTime? tryParseIsoDate(String? iso) {
    if (iso == null || iso.trim().isEmpty) return null;
    return DateTime.tryParse(iso.trim());
  }

  static String formatIsoDateShort(String? iso) {
    final dt = tryParseIsoDate(iso);
    if (dt == null) return iso ?? '—';
    return DateFormat('dd/MM/yyyy').format(dt);
  }

  static String formatIsoDateCompact(String? iso) {
    final dt = tryParseIsoDate(iso);
    if (dt == null) return iso ?? '—';
    return DateFormat('dd/MM').format(dt);
  }

  static String formatIsoDateWeekday(String? iso) {
    final dt = tryParseIsoDate(iso);
    if (dt == null) return iso ?? '—';
    try {
      return DateFormat('EEE dd/MM', 'es_PE').format(dt);
    } catch (_) {
      return DateFormat('dd/MM/yyyy').format(dt);
    }
  }

  static String formatDateTimeShort(String? iso) {
    final dt = tryParseIsoDate(iso);
    if (dt == null) return 'Sin registro';
    final local = dt.isUtc ? dt.toLocal() : dt;
    return DateFormat('dd/MM/yyyy HH:mm').format(local);
  }

  static String formatDecimal(double? value, {int decimals = 1}) {
    if (value == null) return '—';
    return value.toStringAsFixed(decimals);
  }

  static String formatPercentSigned(double value, {int decimals = 1}) {
    final prefix = value >= 0 ? '+' : '';
    return '$prefix${value.toStringAsFixed(decimals)} %';
  }
}
