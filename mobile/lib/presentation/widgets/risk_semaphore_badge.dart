import 'package:flutter/material.dart';

import '../../core/epidemiology_constants.dart';

class RiskSemaphoreBadge extends StatelessWidget {
  final NivelRiesgo nivelRiesgo;
  final bool compact;

  const RiskSemaphoreBadge({
    super.key,
    required this.nivelRiesgo,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    final icon = switch (nivelRiesgo) {
      NivelRiesgo.bajo => Icons.check_circle_outline,
      NivelRiesgo.moderado => Icons.visibility_outlined,
      NivelRiesgo.alertaCalibrada => Icons.warning_amber_rounded,
      NivelRiesgo.alertaAltaP75 => Icons.emergency_outlined,
    };

    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 8 : 10,
        vertical: compact ? 4 : 5,
      ),
      decoration: BoxDecoration(
        color: nivelRiesgo.softBackground,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: nivelRiesgo.borderColor),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: compact ? 13 : 15, color: nivelRiesgo.color),
          const SizedBox(width: 5),
          Text(
            compact ? nivelRiesgo.shortLabel : nivelRiesgo.label,
            style: TextStyle(
              fontSize: compact ? 11 : 12,
              fontWeight: FontWeight.w700,
              color: nivelRiesgo.color,
            ),
          ),
        ],
      ),
    );
  }
}
