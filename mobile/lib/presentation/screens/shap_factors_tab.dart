import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/app_theme.dart';
import '../../core/epidemiology_constants.dart';
import '../../core/formatters.dart';
import '../../data/api_models.dart';
import '../app_controller.dart';
import '../widgets/inertia_badge.dart';
import '../widgets/risk_semaphore_badge.dart';

class ShapFactorsTab extends StatelessWidget {
  final AppController controller;

  const ShapFactorsTab({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    final isWeekly = controller.explainScale == 'SEMANAL_WSUN';
    final dates = isWeekly
        ? controller.availableWeeklyExplainDates
        : controller.availableDailyExplainDates;
    final selectedDate = controller.explainDate;
    final explain = controller.explainData;

    return RefreshIndicator(
      onRefresh: () => controller.loadExplain(),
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
                    'Factores que Explican el Riesgo',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Variables que aumentan o reducen las emergencias esperadas respecto al promedio habitual de Chiclayo.',
                    style: TextStyle(fontSize: 12, color: AppTheme.slateMuted),
                  ),
                  const SizedBox(height: 12),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(
                        value: 'DIARIA',
                        icon: Icon(Icons.today_outlined, size: 17),
                        label: Text('Escala Diaria'),
                      ),
                      ButtonSegment(
                        value: 'SEMANAL_WSUN',
                        icon: Icon(Icons.view_week_outlined, size: 17),
                        label: Text('Escala Semanal'),
                      ),
                    ],
                    selected: {controller.explainScale},
                    onSelectionChanged: (sel) =>
                        controller.setExplainScale(sel.first),
                  ),
                  if (dates.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      initialValue: dates.contains(selectedDate)
                          ? selectedDate
                          : dates.first,
                      decoration: InputDecoration(
                        labelText: isWeekly
                            ? 'Domingo de cierre'
                            : 'Fecha objetivo',
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 10,
                        ),
                      ),
                      items: dates
                          .map(
                            (d) => DropdownMenuItem(
                              value: d,
                              child: Text(
                                AppFormatters.formatIsoDateShort(d),
                                style: const TextStyle(fontSize: 13.5),
                              ),
                            ),
                          )
                          .toList(),
                      onChanged: (value) {
                        if (value != null) {
                          controller.setExplainDate(value);
                        }
                      },
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (controller.explainLoading && explain == null)
            const Padding(
              padding: EdgeInsets.all(24),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (controller.explainError != null && explain == null)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    Text(
                      controller.explainError!,
                      style: const TextStyle(color: Color(0xFFB91C1C)),
                    ),
                    const SizedBox(height: 10),
                    FilledButton(
                      onPressed: () => controller.loadExplain(),
                      child: const Text('Reintentar análisis'),
                    ),
                  ],
                ),
              ),
            )
          else if (explain != null) ...[
            _ExplainSummaryCard(explain: explain),
            const SizedBox(height: 12),
            _TopDriversCard(factors: explain.explicacion.topFactores),
            const SizedBox(height: 12),
            _ThesisBlocksCard(blocks: explain.explicacion.resumenBloques),
          ] else
            const Card(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: Text('Seleccione una fecha para consultar los factores de riesgo.'),
              ),
            ),
        ],
      ),
    );
  }
}

class _ExplainSummaryCard extends StatelessWidget {
  final ExplainResponse explain;

  const _ExplainSummaryCard({required this.explain});

  @override
  Widget build(BuildContext context) {
    final exp = explain.explicacion;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Objetivo: ${AppFormatters.formatIsoDateShort(explain.fechaObjetivo)}',
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                ),
                RiskSemaphoreBadge(nivelRiesgo: explain.nivelRiesgo),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: _MiniStat(
                    label: 'Promedio habitual',
                    value: '${exp.baseValueCasos.toStringAsFixed(1)} casos',
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _MiniStat(
                    label: 'Estimación actual',
                    value: '${explain.prediccion.toStringAsFixed(1)} casos',
                    valueColor: explain.nivelRiesgo.color,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            InertiaBadge(
              modoInercia: explain.modoInercia,
              diasSinDatoOficial: explain.diasSinDatoOficial,
            ),
          ],
        ),
      ),
    );
  }
}

class _MiniStat extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;

  const _MiniStat({
    required this.label,
    required this.value,
    this.valueColor,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(fontSize: 11, color: AppTheme.slateMuted),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          style: TextStyle(
            fontSize: 13.5,
            fontWeight: FontWeight.w700,
            color: valueColor ?? AppTheme.slateInk,
          ),
        ),
      ],
    );
  }
}

class _TopDriversCard extends StatelessWidget {
  final List<ShapFactor> factors;

  const _TopDriversCard({required this.factors});

  @override
  Widget build(BuildContext context) {
    final top = factors.take(8).toList();
    final maxAbsPct = top.fold<double>(
      1.0,
      (prev, f) => math.max(prev, f.impactoPorcentual.abs()),
    );

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Principales Factores de Riesgo',
              style: TextStyle(
                fontSize: 14.5,
                fontWeight: FontWeight.w700,
                color: AppTheme.slateInk,
              ),
            ),
            const SizedBox(height: 4),
            const Text(
              'Naranja aumenta el riesgo esperado; verde azulado lo reduce.',
              style: TextStyle(fontSize: 11.5, color: AppTheme.slateMuted),
            ),
            const SizedBox(height: 12),
            if (top.isEmpty)
              const Text('No hay factores de riesgo disponibles.')
            else
              for (final f in top) ...[
                _DivergingFactorRow(factor: f, maxAbsPct: maxAbsPct),
                const SizedBox(height: 10),
              ],
          ],
        ),
      ),
    );
  }
}

class _DivergingFactorRow extends StatelessWidget {
  final ShapFactor factor;
  final double maxAbsPct;

  const _DivergingFactorRow({
    required this.factor,
    required this.maxAbsPct,
  });

  @override
  Widget build(BuildContext context) {
    final ratio = (factor.impactoPorcentual.abs() / maxAbsPct).clamp(0.05, 1.0);
    final barColor = factor.incrementa
        ? const Color(0xFFEA580C)
        : AppTheme.primaryTeal;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                factor.etiqueta.isNotEmpty ? factor.etiqueta : factor.variable,
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.slateInk,
                ),
              ),
            ),
            Text(
              AppFormatters.formatPercentSigned(factor.impactoPorcentual),
              style: TextStyle(
                fontSize: 12.5,
                fontWeight: FontWeight.w800,
                color: barColor,
              ),
            ),
          ],
        ),
        const SizedBox(height: 2),
        Text(
          '${factor.bloque} · Valor medido: ${factor.valorVariable.toStringAsFixed(2)}',
          style: const TextStyle(fontSize: 11, color: AppTheme.slateMuted),
        ),
        const SizedBox(height: 4),
        LayoutBuilder(
          builder: (context, constraints) {
            final half = constraints.maxWidth / 2;
            final barWidth = half * ratio;
            return SizedBox(
              height: 10,
              child: Stack(
                children: [
                  Container(
                    height: 8,
                    decoration: BoxDecoration(
                      color: const Color(0xFFF1F5F9),
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                  Positioned(
                    left: half - 0.5,
                    top: 0,
                    bottom: 2,
                    child: Container(
                      width: 1,
                      color: const Color(0xFF94A3B8),
                    ),
                  ),
                  Positioned(
                    left: factor.incrementa ? half : (half - barWidth),
                    width: barWidth,
                    top: 0,
                    height: 8,
                    child: Container(
                      decoration: BoxDecoration(
                        color: barColor,
                        borderRadius: BorderRadius.circular(999),
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ],
    );
  }
}

class _ThesisBlocksCard extends StatelessWidget {
  final List<ShapBlockSummary> blocks;

  const _ThesisBlocksCard({required this.blocks});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Resumen por Dimensión de Riesgo',
              style: TextStyle(
                fontSize: 14.5,
                fontWeight: FontWeight.w700,
                color: AppTheme.slateInk,
              ),
            ),
            const SizedBox(height: 10),
            for (final b in blocks) ...[
              _BlockTile(block: b),
              const SizedBox(height: 8),
            ],
          ],
        ),
      ),
    );
  }
}

class _BlockTile extends StatelessWidget {
  final ShapBlockSummary block;

  const _BlockTile({required this.block});

  @override
  Widget build(BuildContext context) {
    final pctNeto = block.impactoPorcentualNeto;
    final positive = pctNeto >= 0;
    final color = positive ? const Color(0xFFEA580C) : AppTheme.primaryTeal;

    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: const Color(0xFFF8FAFC),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppTheme.cardBorder),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  block.bloque,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.slateInk,
                  ),
                ),
              ),
              Text(
                'Efecto neto: ${AppFormatters.formatPercentSigned(pctNeto)}',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: color,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          ClipRRect(
            borderRadius: BorderRadius.circular(999),
            child: LinearProgressIndicator(
              value: (block.participacionImportanciaPct / 100).clamp(0.0, 1.0),
              minHeight: 6,
              backgroundColor: const Color(0xFFE2E8F0),
              color: AppTheme.primaryTeal,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'Peso relativo: ${block.participacionImportanciaPct.toStringAsFixed(1)} % · ${block.nVariables} variables',
            style: const TextStyle(fontSize: 11, color: AppTheme.slateMuted),
          ),
        ],
      ),
    );
  }
}
