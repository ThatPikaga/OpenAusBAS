import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'data/app_controller.dart';
import 'data/app_paths.dart';
import 'ui/theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    final paths = await AppPaths.resolve();
    final controller = AppController(paths, autoCheckRulesOnStartup: true);
    await controller.init();
    runApp(BasMateApp(controller: controller));
  } catch (error) {
    runApp(_FatalApp(error: error));
  }
}

class _FatalApp extends StatelessWidget {
  final Object error;

  const _FatalApp({required this.error});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      theme: basTheme(Brightness.light),
      home: Scaffold(
        body: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(28),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.error_outline, size: 42),
                const SizedBox(height: 16),
                Text(
                  'OpenAusBAS could not start',
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: 8),
                Text(error.toString()),
                const SizedBox(height: 16),
                const Text(
                  'Your .qbs files have not been touched. Restart the app, '
                  'or copy them off the phone before trying again.',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
