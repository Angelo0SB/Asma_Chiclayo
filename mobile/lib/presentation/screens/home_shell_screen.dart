import 'package:flutter/material.dart';

import '../../core/app_theme.dart';
import '../../core/epidemiology_constants.dart';
import '../app_controller.dart';
import 'alerts_home_tab.dart';
import 'forecast_tab.dart';
import 'registry_settings_tab.dart';
import 'shap_factors_tab.dart';

class HomeShellScreen extends StatefulWidget {
  final AppController controller;

  const HomeShellScreen({super.key, required this.controller});

  @override
  State<HomeShellScreen> createState() => _HomeShellScreenState();
}

class _HomeShellScreenState extends State<HomeShellScreen> {
  int _currentIndex = 0;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final screens = [
          AlertsHomeTab(controller: widget.controller),
          ForecastTab(controller: widget.controller),
          ShapFactorsTab(controller: widget.controller),
          RegistrySettingsTab(controller: widget.controller),
        ];

        return Scaffold(
          appBar: AppBar(
            titleSpacing: 16,
            title: const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(EpidemiologyConstants.appTitle),
                Text(
                  EpidemiologyConstants.institutionalSubtitle,
                  style: TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w500,
                    color: AppTheme.slateMuted,
                  ),
                ),
              ],
            ),
            actions: [
              IconButton(
                tooltip: 'Actualizar datos',
                onPressed: widget.controller.loadingData
                    ? null
                    : () => widget.controller.refreshAll(),
                icon: widget.controller.loadingData
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.refresh),
              ),
            ],
          ),
          body: IndexedStack(
            index: _currentIndex,
            children: screens,
          ),
          bottomNavigationBar: NavigationBar(
            selectedIndex: _currentIndex,
            onDestinationSelected: (idx) => setState(() => _currentIndex = idx),
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.health_and_safety_outlined),
                selectedIcon: Icon(Icons.health_and_safety),
                label: 'Inicio',
              ),
              NavigationDestination(
                icon: Icon(Icons.bar_chart_outlined),
                selectedIcon: Icon(Icons.bar_chart),
                label: 'Pronóstico',
              ),
              NavigationDestination(
                icon: Icon(Icons.insights_outlined),
                selectedIcon: Icon(Icons.insights),
                label: 'Factores',
              ),
              NavigationDestination(
                icon: Icon(Icons.tune_outlined),
                selectedIcon: Icon(Icons.tune),
                label: 'Registro',
              ),
            ],
          ),
        );
      },
    );
  }
}
