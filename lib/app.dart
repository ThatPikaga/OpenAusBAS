import 'package:material_ui/material_ui.dart';

import 'data/app_controller.dart';
import 'ui/setup/onboarding.dart';
import 'ui/shell.dart';
import 'ui/theme/app_theme.dart';
import 'ui/widgets/app_update_watcher.dart';
import 'ui/widgets/cloud_conflict_prompt.dart';

class BasMateApp extends StatelessWidget {
  final AppController controller;

  const BasMateApp({super.key, required this.controller});

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        return MaterialApp(
          title: 'OpenAusBAS',
          debugShowCheckedModeBanner: false,
          theme: basTheme(Brightness.light),
          darkTheme: basTheme(Brightness.dark),
          themeMode: controller.themeMode,
          home: CloudConflictPrompt(
            controller: controller,
            child: AppUpdateWatcher(
              child: controller.hasWorksheet
                  ? AppShell(controller: controller)
                  : OnboardingScreen(controller: controller),
            ),
          ),
        );
      },
    );
  }
}
