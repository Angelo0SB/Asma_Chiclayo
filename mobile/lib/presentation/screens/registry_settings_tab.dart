import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import '../../core/app_theme.dart';
import '../../core/epidemiology_constants.dart';
import '../../core/formatters.dart';
import '../../data/api_models.dart';
import '../../data/asma_api_client.dart';
import '../app_controller.dart';

class RegistrySettingsTab extends StatefulWidget {
  final AppController controller;

  const RegistrySettingsTab({super.key, required this.controller});

  @override
  State<RegistrySettingsTab> createState() => _RegistrySettingsTabState();
}

class _RegistrySettingsTabState extends State<RegistrySettingsTab> {
  final _manualFormKey = GlobalKey<FormState>();
  final _casesController = TextEditingController();

  late String _selectedDate;
  bool _allowOverrideOfficial = false;
  bool _manualConflict = false;
  String? _manualMessage;
  bool _manualSuccess = false;
  String? _serviceFeedback;

  @override
  void initState() {
    super.initState();
    _selectedDate = widget.controller.summary?.fechaReferencia ??
        DateFormat('yyyy-MM-dd').format(DateTime.now());
  }

  @override
  void dispose() {
    _casesController.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final initial = DateTime.tryParse(_selectedDate) ?? DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime(2017, 1, 1),
      lastDate: DateTime(2030, 12, 31),
    );
    if (picked != null && mounted) {
      setState(() {
        _selectedDate = DateFormat('yyyy-MM-dd').format(picked);
        _manualConflict = false;
        _manualMessage = null;
      });
    }
  }

  Future<void> _submitManual({bool forceOverride = false}) async {
    if (!(_manualFormKey.currentState?.validate() ?? false)) return;
    final count = int.parse(_casesController.text.trim());
    if (forceOverride && !_allowOverrideOfficial) {
      setState(() => _allowOverrideOfficial = true);
    }

    setState(() {
      _manualConflict = false;
      _manualMessage = null;
      _manualSuccess = false;
    });

    try {
      final resp = await widget.controller.submitManualCase(
        ManualCaseRequest(
          fecha: _selectedDate,
          asma: count,
          allowOverrideOfficial: forceOverride || _allowOverrideOfficial,
        ),
      );
      if (!mounted) return;
      setState(() {
        _manualSuccess = true;
        _manualConflict = false;
        _manualMessage = resp.mensaje.isNotEmpty
            ? resp.mensaje
            : 'Registrado correctamente ($count casos para $_selectedDate).';
      });
    } on ApiClientException catch (err) {
      if (!mounted) return;
      setState(() {
        _manualSuccess = false;
        _manualConflict = err.isConflict;
        _manualMessage = err.message;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _manualSuccess = false;
        _manualConflict = false;
        _manualMessage = err.toString();
      });
    }
  }

  Future<void> _verifyService() async {
    setState(() => _serviceFeedback = null);
    final result = await widget.controller.checkServiceHealth();
    if (!mounted) return;
    setState(() {
      if (result != null) {
        _serviceFeedback =
            'Servicio operativo · ${result.baseDatos.registrosDiariosCargados} registros históricos disponibles.';
      } else {
        _serviceFeedback = widget.controller.healthError ??
            'No se pudo verificar el estado del servicio en este momento.';
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final estado = widget.controller.summary?.estadoDatos;
    final health = widget.controller.health;

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Form(
              key: _manualFormKey,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Registro Rápido de Casos (GERESA)',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.slateInk,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Ingresa atenciones diarias J45–J46 en Chiclayo (MANUAL_GERESA) para actualizar la inercia real.',
                    style: TextStyle(fontSize: 12, color: AppTheme.slateMuted),
                  ),
                  const SizedBox(height: 12),
                  InkWell(
                    onTap: _pickDate,
                    borderRadius: BorderRadius.circular(10),
                    child: InputDecorator(
                      decoration: const InputDecoration(
                        labelText: 'Fecha epidemiológica',
                        suffixIcon:
                            Icon(Icons.calendar_today_outlined, size: 18),
                      ),
                      child: Text(
                        '${AppFormatters.formatIsoDateShort(_selectedDate)} ($_selectedDate)',
                        style: const TextStyle(fontSize: 14),
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _casesController,
                    keyboardType: TextInputType.number,
                    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                    decoration: const InputDecoration(
                      labelText: 'Casos de emergencia por asma (J45–J46)',
                      hintText: 'Ej. 6',
                    ),
                    validator: (value) {
                      final trimmed = (value ?? '').trim();
                      final parsed = int.tryParse(trimmed);
                      if (parsed == null || parsed < 0) {
                        return 'Ingrese un número entero mayor o igual a 0.';
                      }
                      return null;
                    },
                  ),
                  const SizedBox(height: 6),
                  SwitchListTile.adaptive(
                    contentPadding: EdgeInsets.zero,
                    value: _allowOverrideOfficial,
                    title: const Text(
                      'Sobrescribir dato oficial MINSA/tesis si existe',
                      style: TextStyle(fontSize: 13),
                    ),
                    onChanged: (v) =>
                        setState(() => _allowOverrideOfficial = v),
                  ),
                  const SizedBox(height: 8),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton.icon(
                      onPressed: widget.controller.submittingManual
                          ? null
                          : () => _submitManual(),
                      icon: widget.controller.submittingManual
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: Colors.white,
                              ),
                            )
                          : const Icon(Icons.save_outlined),
                      label: Text(
                        widget.controller.submittingManual
                            ? 'Guardando...'
                            : 'Registrar casos',
                      ),
                    ),
                  ),
                  if (_manualMessage != null) ...[
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: _manualSuccess
                            ? const Color(0xFFF0FDF4)
                            : _manualConflict
                                ? const Color(0xFFFFFBEB)
                                : const Color(0xFFFEF2F2),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(
                          color: _manualSuccess
                              ? const Color(0xFF86EFAC)
                              : _manualConflict
                                  ? const Color(0xFFFCD34D)
                                  : const Color(0xFFFCA5A5),
                        ),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _manualMessage!,
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: _manualSuccess
                                  ? const Color(0xFF166534)
                                  : _manualConflict
                                      ? const Color(0xFF92400E)
                                      : const Color(0xFF991B1B),
                            ),
                          ),
                          if (_manualConflict) ...[
                            const SizedBox(height: 6),
                            TextButton(
                              onPressed: widget.controller.submittingManual
                                  ? null
                                  : () => _submitManual(forceOverride: true),
                              child: const Text(
                                'Confirmar sobrescritura oficial y reintentar',
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Estado del Servicio y Sincronización',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.slateInk,
                  ),
                ),
                const SizedBox(height: 10),
                _SyncRow(
                  label: 'Última sincronización MINSA',
                  value: AppFormatters.formatDateTimeShort(
                    estado?.ultimaSincronizacionMinsa,
                  ),
                  badge: estado?.estadoUltimaSincronizacionMinsa ?? 'SIN DATO',
                ),
                const SizedBox(height: 6),
                _SyncRow(
                  label: 'Última sincronización Open-Meteo',
                  value: AppFormatters.formatDateTimeShort(
                    estado?.ultimaSincronizacionClima,
                  ),
                  badge: estado?.estadoUltimaSincronizacion ?? 'SIN DATO',
                ),
                if (health != null) ...[
                  const Divider(height: 20),
                  _InfoRow(
                    label: 'Estado operativo',
                    value: health.estado.toUpperCase(),
                    valueColor: health.isOperativo
                        ? const Color(0xFF15803D)
                        : const Color(0xFFD97706),
                  ),
                  _InfoRow(
                    label: 'Base de datos',
                    value:
                        '${health.baseDatos.motor} (${health.baseDatos.conectado ? 'Conectada' : 'Sin conexión'})',
                  ),
                  _InfoRow(
                    label: 'Registros históricos',
                    value:
                        '${health.baseDatos.registrosDiariosCargados} días (${health.baseDatos.rangoFechas?.fechaMin ?? '—'} a ${health.baseDatos.rangoFechas?.fechaMax ?? '—'})',
                  ),
                  _InfoRow(
                    label: 'Modelos predictivos',
                    value:
                        '${EpidemiologyConstants.officialModelLabel} (${health.modelosActivos.escalaDiaria?.nFeatures ?? 109} / ${health.modelosActivos.escalaSemanal?.nFeatures ?? 48} var.)',
                  ),
                ],
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: widget.controller.loadingData
                            ? null
                            : () => widget.controller
                                .refreshAll(triggerAutoNotification: false),
                        icon: const Icon(Icons.sync, size: 18),
                        label: const Text('Actualizar datos'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: FilledButton.tonalIcon(
                        onPressed: widget.controller.checkingHealth
                            ? null
                            : _verifyService,
                        icon: widget.controller.checkingHealth
                            ? const SizedBox(
                                width: 15,
                                height: 15,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                ),
                              )
                            : const Icon(Icons.verified_outlined, size: 18),
                        label: const Text('Verificar servicio'),
                      ),
                    ),
                  ],
                ),
                if (_serviceFeedback != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    _serviceFeedback!,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: widget.controller.healthError == null
                          ? const Color(0xFF15803D)
                          : const Color(0xFFB91C1C),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Notificaciones Epidemiológicas Locales',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.slateInk,
                  ),
                ),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  value: widget.controller.autoNotifyOnAlert,
                  title: const Text(
                    'Notificar automáticamente al refrescar si hay alerta activa',
                    style: TextStyle(fontSize: 13),
                  ),
                  onChanged: (v) =>
                      widget.controller.setAutoNotifyOnAlert(v),
                ),
                const SizedBox(height: 6),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: () async {
                      await widget.controller.triggerAlertNotificationNow();
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content: Text(
                            'Notificación local de vigilancia enviada.',
                          ),
                        ),
                      );
                    },
                    icon: const Icon(Icons.notifications_active_outlined),
                    label: const Text('Disparar notificación local de alerta'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _SyncRow extends StatelessWidget {
  final String label;
  final String value;
  final String badge;

  const _SyncRow({
    required this.label,
    required this.value,
    required this.badge,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                label,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppTheme.slateMuted,
                ),
              ),
              Text(
                value,
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.slateInk,
                ),
              ),
            ],
          ),
        ),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
            color: const Color(0xFFF1F5F9),
            borderRadius: BorderRadius.circular(999),
          ),
          child: Text(
            badge,
            style: const TextStyle(
              fontSize: 10.5,
              fontWeight: FontWeight.w700,
              color: AppTheme.slateInk,
            ),
          ),
        ),
      ],
    );
  }
}

class _InfoRow extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;

  const _InfoRow({
    required this.label,
    required this.value,
    this.valueColor,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2.5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '$label: ',
            style: const TextStyle(fontSize: 12, color: AppTheme.slateMuted),
          ),
          Expanded(
            child: Text(
              value,
              textAlign: TextAlign.right,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: valueColor ?? AppTheme.slateInk,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
