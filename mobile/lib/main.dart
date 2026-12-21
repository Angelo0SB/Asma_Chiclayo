import 'package:flutter/material.dart';

import 'core/app_theme.dart';
import 'core/epidemiology_constants.dart';
import 'core/formatters.dart';
import 'data/asma_api_client.dart';
import 'presentation/app_controller.dart';
import 'presentation/screens/home_shell_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await AppFormatters.ensureLocaleInitialized();

  final controller = AppController(apiClient: DioAsmaApiClient());
  await controller.initialize();

  runApp(AsmaChiclayoApp(controller: controller));
}

class AsmaChiclayoApp extends StatelessWidget {
  final AppController controller;

  const AsmaChiclayoApp({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: EpidemiologyConstants.appTitle,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.buildLightTheme(),
      home: HomeShellScreen(controller: controller),
    );
  }
}
