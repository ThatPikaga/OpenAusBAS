import 'package:bas_mate/ui/theme/app_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

BorderRadiusGeometry cardRadius(ThemeData theme) =>
    (theme.cardTheme.shape as RoundedRectangleBorder).borderRadius;

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('light and dark themes build with the classic rounded look', () {
    for (final brightness in Brightness.values) {
      final theme = basTheme(brightness);
      expect(theme.extension<BasTint>(), isNotNull);
      expect(theme.colorScheme.brightness, brightness);
      expect(theme.scaffoldBackgroundColor, isNotNull);
      expect(cardRadius(theme), BorderRadius.circular(20));
      expect(theme.cardTheme.elevation, 0);
      expect(
        (theme.inputDecorationTheme.border as OutlineInputBorder).borderRadius,
        BorderRadius.circular(14),
      );
    }
  });

  test('classic palette keeps the existing colours', () {
    final light = basTheme(Brightness.light);
    final dark = basTheme(Brightness.dark);
    expect(light.colorScheme.primary, const Color(0xFF1F9D78));
    expect(dark.colorScheme.primary, const Color(0xFF3FBF92));
    expect(light.extension<BasTint>()!.income, BasTint.light.income);
    expect(dark.extension<BasTint>()!.income, BasTint.dark.income);
    expect(light.cardTheme.elevation, 0);
    expect(dark.cardTheme.elevation, 0);
  });
}
