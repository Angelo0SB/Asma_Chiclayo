import 'package:dio/dio.dart';

import '../core/epidemiology_constants.dart';
import 'api_models.dart';

class ApiClientException implements Exception {
  final String message;
  final int? statusCode;
  final bool isConflict;

  const ApiClientException(
    this.message, {
    this.statusCode,
    this.isConflict = false,
  });

  @override
  String toString() => message;
}

abstract class AsmaApiDataSource {
  Future<HealthResponse> fetchHealth();
  Future<DashboardSummary> fetchDashboardSummary();
  Future<DailyPredictionsResponse> fetchDailyPredictions({int days = 7});
  Future<WeeklyPredictionsResponse> fetchWeeklyPredictions({int weeks = 12});
  Future<ExplainResponse> fetchDailyExplain(String fecha, {int topN = 8});
  Future<ExplainResponse> fetchWeeklyExplain(
    String fechaDomingo, {
    int topN = 8,
  });
  Future<ManualCasesResponse> submitManualCase(ManualCaseRequest request);
}

class DioAsmaApiClient implements AsmaApiDataSource {
  final Dio _dio;

  DioAsmaApiClient({String baseUrl = EpidemiologyConstants.apiBaseUrl})
      : _dio = _buildDio(_normalizeApiBaseUrl(baseUrl));

  static String _normalizeApiBaseUrl(String raw) {
    var clean = raw.trim();
    while (clean.endsWith('/')) {
      clean = clean.substring(0, clean.length - 1);
    }
    if (clean.endsWith('/api/v1')) {
      return clean;
    }
    if (clean.endsWith('/api')) {
      return '$clean/v1';
    }
    return '$clean/api/v1';
  }

  static Dio _buildDio(String apiBaseUrl) {
    return Dio(
      BaseOptions(
        baseUrl: apiBaseUrl,
        connectTimeout: const Duration(seconds: 12),
        receiveTimeout: const Duration(seconds: 30),
        sendTimeout: const Duration(seconds: 15),
        headers: const {'Accept': 'application/json'},
      ),
    );
  }

  @override
  Future<HealthResponse> fetchHealth() async {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>('/health');
      return HealthResponse.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<DashboardSummary> fetchDashboardSummary() async {
    return _guard(() async {
      final response =
          await _dio.get<Map<String, dynamic>>('/dashboard/summary');
      return DashboardSummary.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<DailyPredictionsResponse> fetchDailyPredictions({int days = 7}) async {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/predictions/daily',
        queryParameters: {'days': days},
      );
      return DailyPredictionsResponse.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<WeeklyPredictionsResponse> fetchWeeklyPredictions({
    int weeks = 12,
  }) async {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/predictions/weekly',
        queryParameters: {'weeks': weeks},
      );
      return WeeklyPredictionsResponse.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<ExplainResponse> fetchDailyExplain(
    String fecha, {
    int topN = 8,
  }) async {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/explain/daily/$fecha',
        queryParameters: {'top_n': topN},
      );
      return ExplainResponse.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<ExplainResponse> fetchWeeklyExplain(
    String fechaDomingo, {
    int topN = 8,
  }) async {
    return _guard(() async {
      final response = await _dio.get<Map<String, dynamic>>(
        '/explain/weekly/$fechaDomingo',
        queryParameters: {'top_n': topN},
      );
      return ExplainResponse.fromJson(response.data ?? const {});
    });
  }

  @override
  Future<ManualCasesResponse> submitManualCase(
    ManualCaseRequest request,
  ) async {
    return _guard(() async {
      final response = await _dio.post<Map<String, dynamic>>(
        '/cases/manual',
        data: request.toJson(),
      );
      return ManualCasesResponse.fromJson(response.data ?? const {});
    });
  }

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      final status = err.response?.statusCode;
      final body = err.response?.data;
      String? detail;
      if (body is Map) {
        final rawDetail = body['detail'];
        if (rawDetail is String) {
          detail = rawDetail;
        } else if (rawDetail != null) {
          detail = rawDetail.toString();
        }
      }

      if (status == 409) {
        throw ApiClientException(
          detail ??
              'Conflicto de protección de datos oficiales (HTTP 409). Active la confirmación explícita para sobrescribir.',
          statusCode: 409,
          isConflict: true,
        );
      }

      if (detail != null && detail.trim().isNotEmpty) {
        throw ApiClientException(detail, statusCode: status);
      }

      if (err.type == DioExceptionType.connectionTimeout ||
          err.type == DioExceptionType.receiveTimeout ||
          err.type == DioExceptionType.connectionError) {
        throw ApiClientException(
          'No se pudo conectar con el servicio de vigilancia epidemiológica. Verifica tu conexión a internet e intenta nuevamente.',
          statusCode: status,
        );
      }

      throw ApiClientException(
        'Error HTTP ${status ?? ''} al consultar el servicio: ${err.message ?? 'Error de red'}',
        statusCode: status,
      );
    } catch (err) {
      if (err is ApiClientException) rethrow;
      throw ApiClientException('Error inesperado al procesar datos: $err');
    }
  }
}
