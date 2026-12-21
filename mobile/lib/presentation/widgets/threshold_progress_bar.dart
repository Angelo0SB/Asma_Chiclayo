import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/epidemiology_constants.dart';

class ThresholdProgressBar extends StatelessWidget {
  final double prediccion;
  final double corteF1;
  final double umbralP75;
  final NivelRiesgo nivelRiesgo;

  const ThresholdProgressBar({
    super.key,
    required this.prediccion,
    required this.corteF1,
    required this.umbralP75,
    required this.nivelRiesgo,
  });

  @override
  Widget build(BuildContext context) {
    final maxScale = math.max(umbralP75 * 1.25, prediccion * 1.15);
    final fillRatio = (prediccion / maxScale).clamp(0.0, 1.0);
    final f1Ratio = (corteF1 / maxScale).clamp(0.0, 1.0);
    final p75Ratio = (umbralP75 / maxScale).clamp(0.0, 1.0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            return SizedBox(
              height: 18,
              child: Stack(
                alignment: Alignment.centerLeft,
                children: [
                  Container(
                    height: 9,
                    width: width,
                    decoration: BoxDecoration(
                      color: const Color(0xFFE2E8F0),
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    height: 9,
                    width: width * fillRatio,
                    decoration: BoxDecoration(
                      color: nivelRiesgo.color,
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                  Positioned(
                    left: (width * f1Ratio - 1).clamp(0.0, width - 2),
                    top: 1,
                    bottom: 1,
                    child: Container(
                      width: 2.5,
                      color: const Color(0xFFEA580C),
                    ),
                  ),
                  Positioned(
                    left: (width * p75Ratio - 1).clamp(0.0, width - 2),
                    top: 1,
                    bottom: 1,
                    child: Container(
                      width: 2.5,
                      color: const Color(0xFFDC2626),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
        const SizedBox(height: 4),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              'Alerta preventiva: ${corteF1.toStringAsFixed(1)}',
              style: const TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w600,
                color: Color(0xFFEA580C),
              ),
            ),
            Text(
              'Alerta crítica: ${umbralP75.toStringAsFixed(0)}',
              style: const TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w600,
                color: Color(0xFFDC2626),
              ),
            ),
          ],
        ),
      ],
    );
  }
}
