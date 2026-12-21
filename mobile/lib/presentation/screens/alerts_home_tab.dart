import 'package:flutter/material.dart';

import '../../core/app_theme.dart';
import '../../core/epidemiology_constants.dart';
import '../../core/formatters.dart';
import '../../data/api_models.dart';
import '../app_controller.dart';
import '../widgets/inertia_badge.dart';
import '../widgets/risk_semaphore_badge.dart';
import '../widgets/threshold_progress_bar.dart';

class AlertsHomeTab extends StatelessWidget {
  final AppController controller;

  const AlertsHomeTab({
    super.key,
    required this.controller,
  });

  @override
  Widget build(BuildContext context) {
    final summary = controller.summary;

    if (controller.loadingData && summary == null) {
      return const Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            CircularProgressIndicator(),
            SizedBox(height: 12),
            Text('Cargando vigilancia epidemiológica de Chiclayo...'),
          ],
        ),
      );
    }

    if (summary == null) {
      return _ErrorEmptyState(
        message: controller.dataError ??
            'No se pudo establecer comunicación con el servicio de vigilancia epidemiológica. Verifica tu conexión a internet e intenta nuevamente.',
        onRetry: () => controller.refreshAll(triggerAutoNotification: false),
      );
    }

    final hoy = summary.hoy;
    final manana = summary.manana;
    final semanal = summary.semanaEpidemiologicaActual;
    final env = summary.condicionesAmbientalesChiclayo;
    final estado = summary.estadoDatos;

    return RefreshIndicator(
      onRefresh: () => controller.refreshAll(triggerAutoNotification: true),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          if (controller.dataError != null) ...[
            _InlineWarningBanner(
              text: controller.dataError!,
              onTap: () => controller.refreshAll(triggerAutoNotification: false),
            ),
            const SizedBox(height: 12),
          ],
          _ModelHeaderBanner(summary: summary),
          const SizedBox(height: 12),
          _DailyAlertCard(
            title: 'Hoy · ${AppFormatters.formatIsoDateWeekday(hoy.fecha)}',
            subtitle: 'Fecha de referencia: ${AppFormatters.formatIsoDateShort(hoy.fecha)}',
            item: hoy,
          ),
          if (manana != null) ...[
            const SizedBox(height: 12),
            _DailyAlertCard(
              title: 'Mañana · ${AppFormatters.formatIsoDateWeekday(manana.fecha)}',
              subtitle:
                  'Pronóstico a 24 h · ${AppFormatters.formatIsoDateShort(manana.fecha)}',
              item: manana,
            ),
          ],
          if (semanal != null) ...[
            const SizedBox(height: 12),
            _WeeklyAlertCard(item: semanal),
          ],
          const SizedBox(height: 12),
          _EnvironmentSummaryCard(env: env),
          const SizedBox(height: 12),
          _DataStatusFooterCard(estado: estado),
        ],
      ),
    );
  }
}

class _ModelHeaderBanner extends StatelessWidget {
  final DashboardSummary summary;

  const _ModelHeaderBanner({required this.summary});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: AppTheme.primaryTeal.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: AppTheme.primaryTeal.withValues(alpha: 0.25),
        ),
      ),
      child: Row(
        children: [
          const Icon(
            Icons.biotech_outlined,
            color: AppTheme.primaryTeal,
            size: 20,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  EpidemiologyConstants.officialModelLabel,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.slateInk,
                  ),
                ),
                Text(
                  'Referencia: ${AppFormatters.formatIsoDateShort(summary.fechaReferencia)} (${summary.zonaHoraria})',
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: AppTheme.slateMuted,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _DailyAlertCard extends StatelessWidget {
  final String title;
  final String subtitle;
  final DailyPredictionItem item;

  const _DailyAlertCard({
    required this.title,
    required this.subtitle,
    required this.item,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        title,
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: AppTheme.slateInk,
                        ),
                      ),
                      Text(
                        subtitle,
                        style: const TextStyle(
                          fontSize: 12,
                          color: AppTheme.slateMuted,
                        ),
                      ),
                    ],
                  ),
                ),
                RiskSemaphoreBadge(nivelRiesgo: item.nivelRiesgo),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  item.prediccion.toStringAsFixed(1),
                  style: TextStyle(
                    fontSize: 32,
                    fontWeight: FontWeight.w800,
                    height: 1.0,
                    color: item.nivelRiesgo.color,
                  ),
                ),
                const SizedBox(width: 6),
                const Padding(
                  padding: EdgeInsets.only(bottom: 4),
                  child: Text(
                    'casos estimados/día',
                    style: TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.slateMuted,
                    ),
                  ),
                ),
                const Spacer(),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF1F5F9),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    item.asmaReal != null
                        ? 'Asma real: ${item.asmaReal}'
                        : 'Asma real: Pendiente',
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            ThresholdProgressBar(
              prediccion: item.prediccion,
              corteF1: item.corteCalibradoF1,
              umbralP75: item.umbralAlertaP75,
              nivelRiesgo: item.nivelRiesgo,
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                InertiaBadge(
                  modoInercia: item.modoInercia,
                  diasSinDatoOficial: item.diasSinDatoOficial,
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              item.nivelRiesgo.clinicalGuidance,
              style: const TextStyle(
                fontSize: 12,
                color: AppTheme.slateMuted,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _WeeklyAlertCard extends StatelessWidget {
  final WeeklyPredictionItem item;

  const _WeeklyAlertCard({required this.item});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Semana Epidemiológica · ${item.labelSemana}',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: AppTheme.slateInk,
                        ),
                      ),
                      Text(
                        'Cierre domingo (W-SUN): ${AppFormatters.formatIsoDateShort(item.fechaDomingo)}',
                        style: const TextStyle(
                          fontSize: 12,
                          color: AppTheme.slateMuted,
                        ),
                      ),
                    ],
                  ),
                ),
                RiskSemaphoreBadge(nivelRiesgo: item.nivelRiesgo),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  item.prediccion.toStringAsFixed(1),
                  style: TextStyle(
                    fontSize: 30,
                    fontWeight: FontWeight.w800,
                    height: 1.0,
                    color: item.nivelRiesgo.color,
                  ),
                ),
                const SizedBox(width: 6),
                const Padding(
                  padding: EdgeInsets.only(bottom: 4),
                  child: Text(
                    'casos estimados/semana',
                    style: TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.slateMuted,
                    ),
                  ),
                ),
                const Spacer(),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF1F5F9),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'Obs: ${item.asmaRealSemanal ?? '—'} (${item.asmaDiasObservados}/7 d)',
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            ThresholdProgressBar(
              prediccion: item.prediccion,
              corteF1: item.corteCalibradoF1,
              umbralP75: item.umbralAlertaP75,
              nivelRiesgo: item.nivelRiesgo,
            ),
            const SizedBox(height: 10),
            InertiaBadge(
              modoInercia: item.modoInercia,
              diasSinDatoOficial: item.diasSinDatoOficial,
            ),
          ],
        ),
      ),
    );
  }
}

class _EnvironmentSummaryCard extends StatelessWidget {
  final CondicionesAmbientales env;

  const _EnvironmentSummaryCard({required this.env});

  @override
  Widget build(BuildContext context) {
    final pmSupera = env.pm25SuperaOms15;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.air, size: 18, color: AppTheme.primaryTeal),
                const SizedBox(width: 6),
                const Expanded(
                  child: Text(
                    'Condiciones Ambientales en Chiclayo Hoy',
                    style: TextStyle(
                      fontSize: 14.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(
                    color: pmSupera
                        ? const Color(0xFFDC2626).withValues(alpha: 0.12)
                        : const Color(0xFF15803D).withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    pmSupera
                        ? 'PM2.5 > OMS (${env.limiteOmsPm2524h.toStringAsFixed(0)} µg/m³)'
                        : 'PM2.5 bajo OMS (${env.limiteOmsPm2524h.toStringAsFixed(0)} µg/m³)',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: pmSupera
                          ? const Color(0xFFDC2626)
                          : const Color(0xFF15803D),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 8,
              crossAxisSpacing: 8,
              childAspectRatio: 2.35,
              children: [
                _MetricTile(
                  label: 'PM2.5 medio',
                  value: '${AppFormatters.formatDecimal(env.pm25Mean)} µg/m³',
                  caption:
                      'Máx: ${AppFormatters.formatDecimal(env.pm25Max)} µg/m³',
                  highlight: pmSupera,
                ),
                _MetricTile(
                  label: 'SO₂ medio',
                  value: '${AppFormatters.formatDecimal(env.so2Mean)} µg/m³',
                  caption:
                      'Máx: ${AppFormatters.formatDecimal(env.so2Max)} µg/m³',
                ),
                _MetricTile(
                  label: 'Temperatura',
                  value: '${AppFormatters.formatDecimal(env.tempMean)} °C',
                  caption:
                      'DTR: ${AppFormatters.formatDecimal(env.dtr)} °C',
                ),
                _MetricTile(
                  label: 'Humedad específica',
                  value:
                      '${AppFormatters.formatDecimal(env.humedadMean, decimals: 2)} ${env.unidadHumedad}',
                  caption:
                      'Rango: ${AppFormatters.formatDecimal(env.humedadMin)}–${AppFormatters.formatDecimal(env.humedadMax)} ${env.unidadHumedad}',
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _MetricTile extends StatelessWidget {
  final String label;
  final String value;
  final String caption;
  final bool highlight;

  const _MetricTile({
    required this.label,
    required this.value,
    required this.caption,
    this.highlight = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: highlight
            ? const Color(0xFFFEF2F2)
            : const Color(0xFFF8FAFC),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(
          color: highlight
              ? const Color(0xFFFCA5A5)
              : AppTheme.cardBorder,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 11, color: AppTheme.slateMuted),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: TextStyle(
              fontSize: 14.5,
              fontWeight: FontWeight.w700,
              color: highlight ? const Color(0xFFB91C1C) : AppTheme.slateInk,
            ),
          ),
          Text(
            caption,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontSize: 10.5, color: AppTheme.slateMuted),
          ),
        ],
      ),
    );
  }
}

class _DataStatusFooterCard extends StatelessWidget {
  final EstadoDatos estado;

  const _DataStatusFooterCard({required this.estado});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Cobertura de Datos Oficiales y Clima',
              style: TextStyle(
                fontSize: 13.5,
                fontWeight: FontWeight.w700,
                color: AppTheme.slateInk,
              ),
            ),
            const SizedBox(height: 8),
            _StatusRow(
              label: 'Último caso oficial MINSA/GERESA',
              value: AppFormatters.formatIsoDateShort(
                estado.ultimaFechaAsmaOficial,
              ),
            ),
            _StatusRow(
              label: 'Días sin dato oficial hoy',
              value: '${estado.diasSinDatoOficialHoy} días',
            ),
            _StatusRow(
              label: 'Última fecha climática Open-Meteo',
              value: AppFormatters.formatIsoDateShort(estado.ultimaFechaClima),
            ),
            _StatusRow(
              label: 'Total días en base histórica',
              value: '${estado.totalRegistrosDiarios} registros',
            ),
          ],
        ),
      ),
    );
  }
}

class _StatusRow extends StatelessWidget {
  final String label;
  final String value;

  const _StatusRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2.5),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 12, color: AppTheme.slateMuted),
          ),
          Text(
            value,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: AppTheme.slateInk,
            ),
          ),
        ],
      ),
    );
  }
}

class _InlineWarningBanner extends StatelessWidget {
  final String text;
  final VoidCallback onTap;

  const _InlineWarningBanner({required this.text, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: const Color(0xFFFFFBEB),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: const Color(0xFFFCD34D)),
      ),
      child: Row(
        children: [
          const Icon(Icons.info_outline, color: Color(0xFFD97706), size: 18),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              text,
              style: const TextStyle(fontSize: 12, color: Color(0xFF92400E)),
            ),
          ),
          TextButton(onPressed: onTap, child: const Text('Reintentar')),
        ],
      ),
    );
  }
}

class _ErrorEmptyState extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;

  const _ErrorEmptyState({
    required this.message,
    required this.onRetry,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.cloud_off_outlined,
                  size: 40,
                  color: Color(0xFFD97706),
                ),
                const SizedBox(height: 12),
                const Text(
                  'Sin conexión con el servicio de vigilancia',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.slateInk,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  message,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: AppTheme.slateMuted,
                  ),
                ),
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: onRetry,
                  icon: const Icon(Icons.refresh),
                  label: const Text('Reintentar'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
