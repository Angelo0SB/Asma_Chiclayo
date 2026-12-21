import 'package:flutter/material.dart';

import '../../core/epidemiology_constants.dart';

class InertiaBadge extends StatelessWidget {
  final ModoInercia modoInercia;
  final int diasSinDatoOficial;
  final bool compact;

  const InertiaBadge({
    super.key,
    required this.modoInercia,
    required this.diasSinDatoOficial,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    final color = modoInercia.color;
    return Tooltip(
      message: modoInercia.describe(diasSinDatoOficial),
      child: Container(
        padding: EdgeInsets.symmetric(
          horizontal: compact ? 8 : 10,
          vertical: compact ? 4 : 5,
        ),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.10),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: color.withValues(alpha: 0.30)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.timeline, size: compact ? 13 : 14, color: color),
            const SizedBox(width: 4),
            Text(
              compact
                  ? '${modoInercia.apiValue} ($diasSinDatoOficial d)'
                  : 'Inercia ${modoInercia.apiValue} · $diasSinDatoOficial d sin oficial',
              style: TextStyle(
                fontSize: compact ? 11 : 11.5,
                fontWeight: FontWeight.w600,
                color: color,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
