import 'package:material_ui/material_ui.dart';

/// Shared keys used by the guided tutorial to spotlight real controls.
///
/// The same key objects are attached to the live widgets in the app and to
/// the matching [TutorialStep]s in the shell, so the overlay can find their
/// on-screen rectangles without keeping a second layout tree.
class TutorialKeys {
  TutorialKeys._();

  static final navBas = GlobalKey(debugLabel: 'tutorial-nav-bas');
  static final navRecords = GlobalKey(debugLabel: 'tutorial-nav-records');
  static final navReports = GlobalKey(debugLabel: 'tutorial-nav-reports');
  static final navSettings = GlobalKey(debugLabel: 'tutorial-nav-settings');

  static final basHeader = GlobalKey(debugLabel: 'tutorial-bas-header');
  static final basShare = GlobalKey(debugLabel: 'tutorial-bas-share');
  static final basPeriodAnnual = GlobalKey(debugLabel: 'tutorial-bas-annual');
  static final basPeriodQ1 = GlobalKey(debugLabel: 'tutorial-bas-q1');
  static final basPeriodQ2 = GlobalKey(debugLabel: 'tutorial-bas-q2');
  static final basPeriodQ3 = GlobalKey(debugLabel: 'tutorial-bas-q3');
  static final basPeriodQ4 = GlobalKey(debugLabel: 'tutorial-bas-q4');
  static final basPeriodMonthly = GlobalKey(debugLabel: 'tutorial-bas-monthly');
  static final basQuickIncome = GlobalKey(debugLabel: 'tutorial-quick-income');
  static final basQuickExpense = GlobalKey(
    debugLabel: 'tutorial-quick-expense',
  );
  static final basQuickWages = GlobalKey(debugLabel: 'tutorial-quick-wages');
  static final basOptionCard = GlobalKey(debugLabel: 'tutorial-bas-option');
  static final basFormCard = GlobalKey(debugLabel: 'tutorial-bas-form');
  static final basGstCard = GlobalKey(debugLabel: 'tutorial-bas-gst');
  static final basPaygCard = GlobalKey(debugLabel: 'tutorial-bas-payg');
  static final basExportRow = GlobalKey(debugLabel: 'tutorial-bas-export');
  static final basQualityCard = GlobalKey(debugLabel: 'tutorial-bas-quality');

  static final recordsKindIncome = GlobalKey(
    debugLabel: 'tutorial-records-kind-income',
  );
  static final recordsKindExpenses = GlobalKey(
    debugLabel: 'tutorial-records-kind-expenses',
  );
  static final recordsKindWages = GlobalKey(
    debugLabel: 'tutorial-records-kind-wages',
  );
  static final recordsPeriodFilter = GlobalKey(
    debugLabel: 'tutorial-records-period',
  );
  static final recordsFilterButton = GlobalKey(
    debugLabel: 'tutorial-records-filter-button',
  );
  static final recordsAddButton = GlobalKey(debugLabel: 'tutorial-records-add');
  static final recordsCategoriesButton = GlobalKey(
    debugLabel: 'tutorial-records-categories',
  );
  static final recordsFirstRow = GlobalKey(
    debugLabel: 'tutorial-records-first-row',
  );

  static final reportsKindExpenses = GlobalKey(
    debugLabel: 'tutorial-reports-kind-expenses',
  );
  static final reportsPeriodSelector = GlobalKey(
    debugLabel: 'tutorial-reports-period',
  );
  static final reportsModeSelector = GlobalKey(
    debugLabel: 'tutorial-reports-mode',
  );
  static final reportsSummary = GlobalKey(
    debugLabel: 'tutorial-reports-summary',
  );
  static final reportsShare = GlobalKey(debugLabel: 'tutorial-reports-share');

  static final settingsAppearance = GlobalKey(
    debugLabel: 'tutorial-settings-appearance',
  );
  static final settingsRatesButton = GlobalKey(
    debugLabel: 'tutorial-settings-rates-button',
  );
  static final settingsCloudConnect = GlobalKey(
    debugLabel: 'tutorial-settings-cloud-connect',
  );
  static final settingsDataHealth = GlobalKey(
    debugLabel: 'tutorial-settings-data-health',
  );
  static final settingsTutorialTile = GlobalKey(
    debugLabel: 'tutorial-settings-tutorial',
  );
}
