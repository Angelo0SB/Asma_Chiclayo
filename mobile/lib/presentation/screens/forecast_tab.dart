import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../core/app_theme.dart';
import '../../core/epidemiology_constants.dart';
import '../../core/formatters.dart';
import '../../data/api_models.dart';
import '../app_controller.dart';
import '../widgets/inertia_badge.dart';
import '../widgets/risk_semaphore_badge.dart';

enum ForecastScaleMode { diaria, semanal }

class ForecastTab extends StatefulWidget {
  final AppController controller;

  const ForecastTab({super.key, required this.controller});

  @override
  State<ForecastTab> createState() => _ForecastTabState();
}

class _ForecastTabState extends State<ForecastTab> {
  ForecastScaleMode _scaleMode = ForecastScaleMode.diaria;

  @override
  Widget build(BuildContext context) {
    final daily = widget.controller.dailyPredictions;
    final weekly = widget.controller.weeklyPredictions;

    if (widget.controller.loadingData && daily == null && weekly == null) {
      return const Center(child: CircularProgressIndicator());
    }

    return RefreshIndicator(
      onRefresh: () =>
          widget.controller.refreshAll(triggerAutoNotification: false),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Pronóstico Epidemiológico',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Comparación frente a alerta preventiva y crítica (LightGBM Poisson)',
                    style: TextStyle(fontSize: 12, color: AppTheme.slateMuted),
                  ),
                  const SizedBox(height: 12),
                  SegmentedButton<ForecastScaleMode>(
                    segments: const [
                      ButtonSegment(
                        value: ForecastScaleMode.diaria,
                        icon: Icon(Icons.today_outlined, size: 17),
                        label: Text('7 Días (Diario)'),
                      ),
                      ButtonSegment(
                        value: ForecastScaleMode.semanal,
                        icon: Icon(Icons.date_range_outlined, size: 17),
                        label: Text('12 Semanas (Semanal)'),
                      ),
                    ],
                    selected: {_scaleMode},
                    onSelectionChanged: (selected) {
                      setState(() => _scaleMode = selected.first);
                    },
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (_scaleMode == ForecastScaleMode.diaria)
            _DailyForecastBody(response: daily)
          else
            _WeeklyForecastBody(response: weekly),
        ],
      ),
    );
  }
}

class _DailyForecastBody extends StatelessWidget {
  final DailyPredictionsResponse? response;

  const _DailyForecastBody({required this.response});

  @override
  Widget build(BuildContext context) {
    final items = response?.predicciones ?? const <DailyPredictionItem>[];
    if (items.isEmpty) {
      return const Card(
        child: Padding(
          padding: EdgeInsets.all(20),
          child: Text('No hay pronósticos diarios disponibles para mostrar.'),
        ),
      );
    }

    final corte = response?.corteCalibradoF1 ??
        EpidemiologyConstants.corteCalibradoF1Diario;
    final p75 = response?.umbralAlertaP75 ??
        EpidemiologyConstants.umbralAlertaP75Diario;

    final maxVal = items.fold<double>(
      p75,
      (prev, item) => math.max(prev, item.prediccion),
    );
    final maxY = math.max(p75 * 1.25, maxVal * 1.15);

    return Column(
      children: [
        _ForecastBarChartCard(
          title: 'Próximos ${items.length} días — Escala Diaria',
          corteF1: corte,
          umbralP75: p75,
          maxY: maxY,
          labels: items
              .map((e) => AppFormatters.formatIsoDateCompact(e.fecha))
              .toList(),
          values: items.map((e) => e.prediccion).toList(),
          colors: items.map((e) => e.nivelRiesgo.color).toList(),
          tooltipFormatter: (index) {
            final d = items[index];
            final realTxt = d.asmaReal != null ? '\nReal: ${d.asmaReal}' : '';
            return '${AppFormatters.formatIsoDateShort(d.fecha)}\n'
                'Est: ${d.prediccion.toStringAsFixed(1)} casos$realTxt\n'
                '${d.nivelRiesgo.shortLabel}';
          },
        ),
        const SizedBox(height: 12),
        for (final item in items) ...[
          _DailyDetailCard(item: item),
          const SizedBox(height: 10),
        ],
      ],
    );
  }
}

class _WeeklyForecastBody extends StatelessWidget {
  final WeeklyPredictionsResponse? response;

  const _WeeklyForecastBody({required this.response});

  @override
  Widget build(BuildContext context) {
    final items = response?.predicciones ?? const <WeeklyPredictionItem>[];
    if (items.isEmpty) {
      return const Card(
        child: Padding(
          padding: EdgeInsets.all(20),
          child: Text('No hay estimaciones semanales disponibles.'),
        ),
      );
    }

    final corte = response?.corteCalibradoF1 ??
        EpidemiologyConstants.corteCalibradoF1Semanal;
    final p75 = response?.umbralAlertaP75 ??
        EpidemiologyConstants.umbralAlertaP75Semanal;

    final maxVal = items.fold<double>(
      p75,
      (prev, item) => math.max(prev, item.prediccion),
    );
    final maxY = math.max(p75 * 1.20, maxVal * 1.15);

    return Column(
      children: [
        _ForecastBarChartCard(
          title: 'Últimas ${items.length} semanas epidemiológicas',
          corteF1: corte,
          umbralP75: p75,
          maxY: maxY,
          labels: items
              .asMap()
              .entries
              .map(
                (entry) => items.length > 8 && entry.key.isOdd
                    ? ''
                    : 'S${entry.value.semanaIso}',
              )
              .toList(),
          values: items.map((e) => e.prediccion).toList(),
          colors: items.map((e) => e.nivelRiesgo.color).toList(),
          tooltipFormatter: (index) {
            final w = items[index];
            final obs = w.asmaRealSemanal != null
                ? '\nReal (${w.asmaDiasObservados}/7 d): ${w.asmaRealSemanal}'
                : '';
            return '${w.labelSemana}\n'
                'Est: ${w.prediccion.toStringAsFixed(1)} casos$obs\n'
                '${w.nivelRiesgo.shortLabel}';
          },
        ),
        const SizedBox(height: 12),
        for (final item in items.reversed) ...[
          _WeeklyDetailCard(item: item),
          const SizedBox(height: 10),
        ],
      ],
    );
  }
}

class _ForecastBarChartCard extends StatelessWidget {
  final String title;
  final double corteF1;
  final double umbralP75;
  final double maxY;
  final List<String> labels;
  final List<double> values;
  final List<Color> colors;
  final String Function(int index) tooltipFormatter;

  const _ForecastBarChartCard({
    required this.title,
    required this.corteF1,
    required this.umbralP75,
    required this.maxY,
    required this.labels,
    required this.values,
    required this.colors,
    required this.tooltipFormatter,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.w700,
                color: AppTheme.slateInk,
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 12,
              runSpacing: 4,
              children: [
                _LegendDot(
                  color: const Color(0xFFEA580C),
                  label: 'Alerta preventiva (${corteF1.toStringAsFixed(1)})',
                ),
                _LegendDot(
                  color: const Color(0xFFDC2626),
                  label: 'Alerta crítica (${umbralP75.toStringAsFixed(0)})',
                ),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 220,
              child: BarChart(
                BarChartData(
                  maxY: maxY,
                  minY: 0,
                  gridData: FlGridData(
                    show: true,
                    drawVerticalLine: false,
                    getDrawingHorizontalLine: (_) => const FlLine(
                      color: Color(0xFFE2E8F0),
                      strokeWidth: 1,
                    ),
                  ),
                  borderData: FlBorderData(show: false),
                  extraLinesData: ExtraLinesData(
                    horizontalLines: [
                      HorizontalLine(
                        y: corteF1,
                        color: const Color(0xFFEA580C),
                        strokeWidth: 1.8,
                        dashArray: [6, 4],
                      ),
                      HorizontalLine(
                        y: umbralP75,
                        color: const Color(0xFFDC2626),
                        strokeWidth: 1.8,
                        dashArray: [3, 3],
                      ),
                    ],
                  ),
                  barTouchData: BarTouchData(
                    enabled: true,
                    touchTooltipData: BarTouchTooltipData(
                      getTooltipItem: (group, groupIndex, rod, rodIndex) {
                        return BarTooltipItem(
                          tooltipFormatter(group.x),
                          const TextStyle(
                            color: Colors.white,
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                          ),
                        );
                      },
                    ),
                  ),
                  titlesData: FlTitlesData(
                    topTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false),
                    ),
                    rightTitles: const AxisTitles(
                      sideTitles: SideTitles(showTitles: false),
                    ),
                    leftTitles: AxisTitles(
                      sideTitles: SideTitles(
                        showTitles: true,
                        reservedSize: 34,
                        getTitlesWidget: (value, meta) => Text(
                          value.toInt().toString(),
                          style: const TextStyle(
                            fontSize: 10.5,
                            color: AppTheme.slateMuted,
                          ),
                        ),
                      ),
                    ),
                    bottomTitles: AxisTitles(
                      sideTitles: SideTitles(
                        showTitles: true,
                        reservedSize: 28,
                        getTitlesWidget: (value, meta) {
                          final idx = value.toInt();
                          if (idx < 0 || idx >= labels.length) {
                            return const SizedBox.shrink();
                          }
                          return Padding(
                            padding: const EdgeInsets.only(top: 6),
                            child: Text(
                              labels[idx],
                              style: const TextStyle(
                                fontSize: 10,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.slateMuted,
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                  ),
                  barGroups: List.generate(values.length, (i) {
                    return BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: values[i],
                          width: values.length > 8 ? 14 : 20,
                          color: colors[i],
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(6),
                          ),
                        ),
                      ],
                    );
                  }),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;

  const _LegendDot({required this.color, required this.label});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 10,
          height: 3,
          color: color,
        ),
        const SizedBox(width: 5),
        Text(
          label,
          style: const TextStyle(
            fontSize: 11.5,
            fontWeight: FontWeight.w600,
            color: AppTheme.slateMuted,
          ),
        ),
      ],
    );
  }
}

class _DailyDetailCard extends StatelessWidget {
  final DailyPredictionItem item;

  const _DailyDetailCard({required this.item});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${AppFormatters.formatIsoDateWeekday(item.fecha)} · ${AppFormatters.formatIsoDateShort(item.fecha)}',
                    style: const TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
                RiskSemaphoreBadge(nivelRiesgo: item.nivelRiesgo, compact: true),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Text(
                  '${item.prediccion.toStringAsFixed(1)} casos est.',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: item.nivelRiesgo.color,
                  ),
                ),
                const SizedBox(width: 10),
                if (item.asmaReal != null)
                  Text(
                    'Real: ${item.asmaReal}',
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.slateInk,
                    ),
                  ),
                const Spacer(),
                InertiaBadge(
                  modoInercia: item.modoInercia,
                  diasSinDatoOficial: item.diasSinDatoOficial,
                  compact: true,
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'PM2.5: ${AppFormatters.formatDecimal(item.pm25Mean)} µg/m³ · '
              'Temp: ${AppFormatters.formatDecimal(item.tempMean)} °C · '
              'DTR: ${AppFormatters.formatDecimal(item.dtr)} °C · '
              'Hum: ${AppFormatters.formatDecimal(item.humedadMean, decimals: 2)} g/kg',
              style: const TextStyle(fontSize: 11.5, color: AppTheme.slateMuted),
            ),
          ],
        ),
      ),
    );
  }
}

class _WeeklyDetailCard extends StatelessWidget {
  final WeeklyPredictionItem item;

  const _WeeklyDetailCard({required this.item});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${item.labelSemana} · Dom ${AppFormatters.formatIsoDateShort(item.fechaDomingo)}',
                    style: const TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
                RiskSemaphoreBadge(nivelRiesgo: item.nivelRiesgo, compact: true),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Text(
                  '${item.prediccion.toStringAsFixed(1)} casos est.',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: item.nivelRiesgo.color,
                  ),
                ),
                const SizedBox(width: 10),
                Text(
                  'Real: ${item.asmaRealSemanal ?? '—'} (${item.asmaDiasObservados}/7 d)',
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: AppTheme.slateInk,
                  ),
                ),
                const Spacer(),
                InertiaBadge(
                  modoInercia: item.modoInercia,
                  diasSinDatoOficial: item.diasSinDatoOficial,
                  compact: true,
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'PM2.5 med/máx: ${AppFormatters.formatDecimal(item.pm25Mean)}/${AppFormatters.formatDecimal(item.pm25Max)} µg/m³ · '
              'Hum: ${AppFormatters.formatDecimal(item.humedadMean, decimals: 2)} g/kg',
              style: const TextStyle(fontSize: 11.5, color: AppTheme.slateMuted),
            ),
          ],
        ),
      ),
    );
  }
}
