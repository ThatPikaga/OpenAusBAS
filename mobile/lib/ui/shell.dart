import 'dart:async';

import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../data/app_controller.dart';
import '../services/sound_service.dart';
import 'records/transaction_editor.dart';
import 'home/bas_screen.dart';
import 'records/records_screen.dart';
import 'reports/reports_screen.dart';
import 'settings/settings_screen.dart';
import 'tutorial/tutorial_keys.dart';
import 'tutorial/tutorial_overlay.dart';

class AppShell extends StatefulWidget {
  final AppController controller;

  const AppShell({super.key, required this.controller});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _index = 0;

  final List<GlobalKey> _tabKeys = [
    TutorialKeys.navBas,
    TutorialKeys.navRecords,
    TutorialKeys.navReports,
    TutorialKeys.navSettings,
  ];
  final GlobalKey _tutorialCardKey = GlobalKey(debugLabel: 'tutorial-card');
  bool _tutorialVisible = false;
  bool _tutorialClosing = false;
  int _tutorialStep = 0;
  int _tutorialHintTick = 0;
  bool _tutorialTapPending = false;
  bool _rectRefreshScheduled = false;
  Rect? _lastTargetRect;

  List<TutorialStep> get _tutorialSteps => [
    const TutorialStep(
      chapter: 'Getting started',
      title: 'Welcome to OpenAusBAS',
      body:
          'This tutorial shows you all the buttons to click to help you manage '
          'your finance records. It uses your current worksheet — a new '
          'worksheet starts blank — and never changes or deletes your data on '
          'its own. Step through with Next and Back, or tap the highlighted '
          'controls when asked. Skip or the close button ends the tour; you can '
          'replay it any time from Settings → Tutorial.',
    ),
    TutorialStep(
      chapter: 'BAS & worksheets',
      title: 'Tap the BAS tab',
      body:
          'The bottom bar switches between BAS, Records, Reports and Settings. '
          'The BAS tab is home for the selected worksheet: the header shows the '
          'business and financial year, and the sheet below calculates every '
          'BAS label as rows are added. Tap the BAS tab to try the navigation.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
      requiresTap: true,
      actionLabel: 'Tap the BAS tab to continue',
    ),
    TutorialStep(
      chapter: 'BAS & worksheets',
      title: 'Choose a BAS period',
      body:
          'The card at the top always shows the amount to pay or refund due for '
          'the selected period, with its due date. Annual adds the four '
          'quarters together and is read-only. Q1 to Q4 show one quarter, '
          'which can be edited, and Monthly sits alongside them. Tap Q2 to '
          'switch the worksheet to the second quarter.',
      tabIndex: 0,
      targetKey: TutorialKeys.basPeriodQ2,
      requiresTap: true,
      actionLabel: 'Tap the Q2 chip to continue',
    ),
    TutorialStep(
      chapter: 'BAS & worksheets',
      title: 'Monthly summary',
      body:
          'Monthly opens a read-only July to June view. Pick a month to see its '
          'GST Summary and PAYG Withholding cards, then share or export that '
          'month as a PDF. Monthly figures are a guide for monthly reporters '
          'and are not part of the quarterly BAS. You do not need to open it '
          'now — tap Next when you are ready.',
      tabIndex: 0,
      targetKey: TutorialKeys.basPeriodMonthly,
    ),
    TutorialStep(
      chapter: 'BAS & worksheets',
      title: 'Quick actions: income, expenses and wages',
      body:
          'These three buttons add a row from anywhere on the BAS tab. Income '
          'and Wage open their forms directly; Expense first asks whether to '
          'scan a receipt or type it in. The worksheet picker behind the '
          'business title switches worksheets, duplicates one into the next '
          'year, or starts a new one with the ATO ABN check.',
      tabIndex: 0,
      targetKey: TutorialKeys.basQuickIncome,
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'Reporting option & form',
      body:
          'This one row shows the GST reporting option and My BAS Form for the '
          'selected quarter — for example "Option 1 · All fields". Tap it to '
          'open a sheet where both are set. Option 1 calculates GST and '
          'reports quarterly (the usual choice); Option 2 reports annually '
          'with a quarterly instalment summary; Option 3 pays a GST instalment '
          'using G21 to G24.',
      tabIndex: 0,
      targetKey: TutorialKeys.basOptionCard,
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'My BAS Form',
      body:
          'In the same Reporting option & form sheet, My BAS Form picks the '
          'form you lodge: Show All Options, Simpler BAS, or Form A, C, D, F, U, '
          'V, W or X. The choice is saved with the worksheet and hides labels '
          'that form does not use. Hidden amounts still count in the totals, '
          'and a note under the row lists any that are not zero.',
      tabIndex: 0,
      targetKey: TutorialKeys.basFormCard,
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'GST labels and editable rows',
      body:
          'The GST card lists sales and purchases for the period: G1 Total '
          'sales (income is stored GST-inclusive), G2 Export sales, G3 Other '
          'GST-free sales, G10 Capital purchases and G11 Non-capital '
          'purchases. Under Option 1, 1A is the GST inside G1 minus G2 and G3 '
          'and 1B is the GST credit on purchases. Tap a row with a pencil to '
          'enter an amount for the quarter.',
      tabIndex: 0,
      targetKey: TutorialKeys.basGstCard,
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'PAYG, summaries and smart checks',
      body:
          'The PAYG card shows W1 Total salary and wages, W2 amounts withheld '
          'from W1, W3 Other amounts withheld, W4 Withheld with no ABN quoted '
          'and W5 Total withheld (W2 + W4 + W3). The summary cards hold the '
          'remaining labels, including 5A PAYG instalments via T7–T9, and the '
          'payment card works out 8A, 8B and 9. Smart Checks and Data health '
          'flag anomalies, missing categories, out-of-year dates and GST that '
          'is not one eleventh.',
      tabIndex: 0,
      targetKey: TutorialKeys.basPaygCard,
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'Export and share the BAS',
      body:
          'The PDF, CSV and TSV buttons at the bottom export every label code '
          'and amount for the period on screen. The share icon at the top also '
          'offers a plain-text summary, copying the summary, and the .qbs data '
          'file. OpenAusBAS only calculates from your .qbs data — it never '
          'lodges a BAS or sends anything to the ATO. Always check every '
          'figure before submitting.',
      tabIndex: 0,
      targetKey: TutorialKeys.basExportRow,
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Tap the Records tab',
      body:
          'Records lists every income, expense and wage row in the worksheet, '
          'grouped by month, with totals pinned above the bottom edge. Tap the '
          'Records tab to open it.',
      tabIndex: 0,
      targetKey: TutorialKeys.navRecords,
      requiresTap: true,
      actionLabel: 'Tap the Records tab to continue',
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Switch kind: income, expenses and wages',
      body:
          'The kind chips show how many rows of each type are in the selected '
          'period. Income rows store GST-inclusive amounts and an income type; '
          'Expense rows store business-use percentage, expense type and an '
          'optional receipt photo; Wage rows store employee, PAYG withholding '
          'and super. Tap Expenses to switch the list.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsKindExpenses,
      requiresTap: true,
      actionLabel: 'Tap Expenses to continue',
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Filter rows by period',
      body:
          'The All and Q1–Q4 chips narrow the list to a BAS period, and the '
          'footer totals follow what is on screen. Tap a period chip to try '
          'the filter.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsPeriodFilter,
      requiresTap: true,
      actionLabel: 'Tap a period chip to continue',
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Search and show matches only',
      body:
          'Search looks through categories, employees, notes, dates and '
          'amounts. While search is active every matching row is highlighted; '
          'the filter icon toggles showing only the matches. Tap the filter '
          'button to toggle it now.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsFilterButton,
      requiresTap: true,
      actionLabel: 'Tap the filter button to continue',
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Add a new row',
      body:
          'The + button adds a row of the selected kind. For expenses it '
          'offers Scan a receipt or Type it in; income and wages open their '
          'forms straight away. Repeating entries can be set on the form, and '
          'matching rows prompt for a possible duplicate before saving. You do '
          'not need to open it now.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsAddButton,
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Categories and the chart of accounts',
      body:
          'The tag icon opens Categories: Income, Expenses and Staff tabs, a '
          'search box, and add, edit, rename and delete controls. Each category '
          'stores whether it includes GST and a default business-use '
          'percentage; each employee stores a superannuation rate. Missing '
          'Australian chart-of-accounts categories can be added from Settings.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsCategoriesButton,
    ),
    TutorialStep(
      chapter: 'Records & categories',
      title: 'Edit rows and export the list',
      body:
          'Tap a row to edit it in the full form, or long-press several rows to '
          'batch edit or delete. Swiping a row left deletes it after '
          'confirmation, and a timestamped backup is made before every change. '
          'The share button in the top bar exports the rows on screen as PDF, '
          'CSV or TSV, following the selected kind, period and search.',
      tabIndex: 1,
      targetKey: TutorialKeys.recordsFirstRow,
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Tap the Reports tab',
      body:
          'Reports turns the same worksheet rows into Income, Expenses, Wages, '
          'Super and Profit & loss reports. Tap the Reports tab to open it.',
      tabIndex: 1,
      targetKey: TutorialKeys.navReports,
      requiresTap: true,
      actionLabel: 'Tap the Reports tab to continue',
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Pick a report',
      body:
          'Swipe the report chips sideways to choose Income, Expenses, Wages, '
          'Super or Profit & loss. Each has its own summary card and table; '
          'Profit & loss subtracts expenses from income excluding GST, and Super '
          'shows superannuation recorded on wages. Tap Expenses to try it.',
      tabIndex: 2,
      targetKey: TutorialKeys.reportsKindExpenses,
      requiresTap: true,
      actionLabel: 'Tap Expenses to continue',
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Choose Month, Quarter or Year',
      body:
          'The period selector changes the report table columns. Month shows '
          'the twelve months plus the annual total, Quarter shows the four '
          'quarters plus annual, and Year shows just the annual figure. Tap a '
          'period to switch it.',
      tabIndex: 2,
      targetKey: TutorialKeys.reportsPeriodSelector,
      requiresTap: true,
      actionLabel: 'Tap a report period to continue',
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Show amounts with or without GST',
      body:
          'The mode selector changes the figures in the report: Inc GST, Ex GST '
          'or GST only. On Wages reports the same choices read With tax, '
          'Without tax and Tax only. Tap a mode to see the explanation and '
          'table change.',
      tabIndex: 2,
      targetKey: TutorialKeys.reportsModeSelector,
      requiresTap: true,
      actionLabel: 'Tap a GST mode to continue',
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Read the summary and table',
      body:
          'The summary card shows the annual total, number of categories or '
          'employees, and the mode in use. Swipe the table sideways to see '
          'every period; rows are grouped by category or employee with bold '
          'totals. Everything comes from this worksheet only.',
      tabIndex: 2,
      targetKey: TutorialKeys.reportsSummary,
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Share a report as PDF, CSV or TSV',
      body:
          'The share button exports the current table as a formatted PDF, CSV '
          'or TSV. On Android it opens the share sheet; in a browser it '
          'downloads the file. PDF is ready to print or send, and CSV/TSV open '
          'in any spreadsheet. No export runs unless you choose it.',
      tabIndex: 2,
      targetKey: TutorialKeys.reportsShare,
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'Tap the Settings tab',
      body:
          'Settings holds your current worksheet details, data files and '
          'backups, optional cloud backup, categories, appearance, the '
          'rate table and About. Tap the Settings tab to finish the tour there.',
      tabIndex: 2,
      targetKey: TutorialKeys.navSettings,
      requiresTap: true,
      actionLabel: 'Tap the Settings tab to continue',
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'Appearance and sound',
      body:
          'Choose System, Light or Dark to change the whole app immediately; '
          'the classic layout and rounded cards are used everywhere. Sound '
          'effects toggles subtle taps and chimes when you save, delete or '
          'finish the tour. Tap Dark, Light or System to try a theme.',
      tabIndex: 3,
      targetKey: TutorialKeys.settingsAppearance,
      requiresTap: true,
      actionLabel: 'Tap a theme option to continue',
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'Keep the rate table current',
      body:
          'The rate table shows the GST and super rates used for the worksheet, '
          'when it was last checked, and a Check for updates button. OpenAusBAS '
          'checks its published rules.json on GitHub (kept up to date from ATO '
          'sources, not a live ato.gov.au API) on launch and when you ask; only '
          'that check uses the network, and the bundled copy stays as a '
          'fallback. You do not need to run a check during the tour.',
      tabIndex: 3,
      targetKey: TutorialKeys.settingsRatesButton,
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'Optional cloud backup',
      body:
          'Choose Google Drive, Dropbox or Nextcloud. For Google Drive tap Sign '
          'in with Google; for Dropbox approve in your browser and paste the '
          'code Dropbox shows; for Nextcloud enter your server URL, username '
          'and an app password. Connected devices share one hidden '
          'openausbas-sync.qbs file — for Drive in appDataFolder, and for '
          'Dropbox/Nextcloud under OpenAusBAS. There is no OpenAusBAS server or '
          'account. With Auto sync on, edits push in the background; '
          'conflicting copies are both kept as backup files. The tour never '
          'signs you in.',
      tabIndex: 3,
      targetKey: TutorialKeys.settingsCloudConnect,
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'Data files, backups and data health',
      body:
          'Data files lists every .qbs file in the app and lets you open, share '
          'or import one. Backups keeps automatic snapshots made before '
          'changes, plus Back up now for a manual copy you can restore. Data '
          'health checks the worksheet for missing dates or categories, '
          'outside-year dates, invalid ABNs and GST that is not one eleventh.',
      tabIndex: 3,
      targetKey: TutorialKeys.settingsDataHealth,
    ),
    TutorialStep(
      chapter: 'Settings & data',
      title: 'About, help and replay',
      body:
          'About shows the Tutorial replay, the app version, source code, the '
          'legal disclaimer and ATO BAS guidance. On the web, This browser '
          'handles installing to the home screen and shows where storage lives.',
      tabIndex: 3,
      targetKey: TutorialKeys.settingsTutorialTile,
    ),
    const TutorialStep(
      chapter: 'All set',
      title: 'All set',
      body:
          'That is the full tour. Your data stays on this device unless you '
          'connect cloud backup, every edit keeps a timestamped backup, '
          'and .qbs files can be exported or imported any time. Replay this tour '
          'from Settings → Tutorial whenever you like. Tap Done to start '
          'bookkeeping.',
    ),
  ];

  @override
  void initState() {
    super.initState();
    GestureBinding.instance.pointerRouter.addGlobalRoute(_onGlobalPointerEvent);
    HardwareKeyboard.instance.addHandler(_onHardwareKey);
    // The web manifest advertises shortcuts as `?screen=…`; honour them when
    // the app is launched from the home screen.
    final screen = Uri.base.queryParameters['screen'];
    var openEditor = false;
    switch (screen) {
      case 'bas':
        _index = 0;
      case 'records':
        _index = 1;
      case 'add-expense':
        _index = 1;
        openEditor = true;
    }
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      if (openEditor) {
        showTxnEditor(context, widget.controller, kind: 'expenses');
      }
      if (!widget.controller.tutorialSeen) {
        _startTutorial();
      }
    });
  }

  @override
  void dispose() {
    GestureBinding.instance.pointerRouter.removeGlobalRoute(
      _onGlobalPointerEvent,
    );
    HardwareKeyboard.instance.removeHandler(_onHardwareKey);
    super.dispose();
  }

  bool _onHardwareKey(KeyEvent event) {
    if (event is KeyDownEvent &&
        event.logicalKey == LogicalKeyboardKey.escape &&
        _tutorialVisible &&
        !_tutorialClosing) {
      unawaited(_finishTutorial());
      return true;
    }
    return false;
  }

  void _onGlobalPointerEvent(PointerEvent event) {
    if (event is! PointerUpEvent) return;
    if (!_tutorialVisible || _tutorialClosing) return;
    final steps = _tutorialSteps;
    final step = steps[_tutorialStep.clamp(0, steps.length - 1)];
    if (!step.requiresTap) return;
    final cardRect = _rectFor(_tutorialCardKey);
    if (cardRect != null && cardRect.contains(event.position)) return;
    final targetRect = _activeTargetRect(step);
    if (targetRect == null) return;
    if (targetRect.inflate(12).contains(event.position)) {
      _completeTutorialTap();
    } else {
      _showWrongTapHint();
    }
  }

  void _completeTutorialTap() {
    if (_tutorialTapPending) return;
    _tutorialTapPending = true;
    // Let the real app widget receive its own tap first, then advance.
    scheduleMicrotask(() {
      _tutorialTapPending = false;
      if (!mounted || !_tutorialVisible || _tutorialClosing) return;
      _nextTutorial();
    });
  }

  void _showWrongTapHint() {
    if (!mounted || !_tutorialVisible) return;
    setState(() => _tutorialHintTick++);
  }

  void _select(int value) {
    widget.controller.playSound(AppSound.tap);
    setState(() => _index = value);
  }

  void _startTutorial() {
    setState(() {
      _index = 0;
      _tutorialStep = 0;
      _tutorialClosing = false;
      _tutorialVisible = true;
      _tutorialHintTick = 0;
    });
    _scheduleEnsureTargetVisible();
  }

  void _goToTutorialStep(int step) {
    final steps = _tutorialSteps;
    final next = step.clamp(0, steps.length - 1);
    final tab = steps[next].tabIndex;
    setState(() {
      _tutorialStep = next;
      if (tab != null) _index = tab;
    });
    _scheduleEnsureTargetVisible();
  }

  void _nextTutorial() {
    if (_tutorialClosing) return;
    final steps = _tutorialSteps;
    if (_tutorialStep >= steps.length - 1) {
      unawaited(_finishTutorial());
      return;
    }
    widget.controller.playSound(AppSound.tap);
    _goToTutorialStep(_tutorialStep + 1);
  }

  void _backTutorial() {
    if (_tutorialClosing || _tutorialStep <= 0) return;
    widget.controller.playSound(AppSound.tap);
    _goToTutorialStep(_tutorialStep - 1);
  }

  Future<void> _finishTutorial() async {
    if (_tutorialClosing) return;
    if (_tutorialVisible) setState(() => _tutorialClosing = true);
    // Wait until `tutorialSeen` has been written and flushed before closing, so
    // a reload or PWA restart never brings the tour back unexpectedly.
    await widget.controller.markTutorialSeen();
    if (!mounted) return;
    setState(() {
      _tutorialVisible = false;
      _tutorialClosing = false;
    });
    widget.controller.playSound(AppSound.success);
  }

  Rect? _rectFor(GlobalKey? key) {
    final context = key?.currentContext;
    if (context == null) return null;
    final box = context.findRenderObject();
    if (box is RenderBox && box.attached && box.hasSize) {
      return box.localToGlobal(Offset.zero) & box.size;
    }
    return null;
  }

  Rect? _activeTargetRect(TutorialStep step) {
    final key = step.targetKey;
    final isNavTarget = key != null && _tabKeys.contains(key);
    if (!isNavTarget && step.tabIndex != null && step.tabIndex != _index) {
      return null;
    }
    return _rectFor(key);
  }

  void _scheduleEnsureTargetVisible() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      unawaited(_ensureTargetVisible());
    });
  }

  Future<void> _ensureTargetVisible() async {
    if (!mounted || !_tutorialVisible) return;
    final steps = _tutorialSteps;
    final step = steps[_tutorialStep.clamp(0, steps.length - 1)];
    final targetContext = step.targetKey?.currentContext;
    if (targetContext == null) return;
    final reduce = MediaQuery.disableAnimationsOf(targetContext);
    try {
      await Scrollable.ensureVisible(
        targetContext,
        alignment: 0.35,
        duration: reduce ? Duration.zero : const Duration(milliseconds: 240),
        curve: Curves.easeOutCubic,
      );
    } catch (_) {
      // Some targets (the nav bar/app bar) live outside a scrollable.
    }
    if (!mounted || !_tutorialVisible) return;
    final rect = _activeTargetRect(step);
    if (rect != _lastTargetRect) setState(() {});
  }

  void _scheduleTutorialRectRefresh() {
    if (_rectRefreshScheduled) return;
    _rectRefreshScheduled = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _rectRefreshScheduled = false;
      if (!mounted || !_tutorialVisible) return;
      final steps = _tutorialSteps;
      final step = steps[_tutorialStep.clamp(0, steps.length - 1)];
      final next = _activeTargetRect(step);
      if (next != _lastTargetRect) setState(() {});
    });
  }

  List<NavigationDestination> _destinations(
    BuildContext context,
    int warnCount,
  ) {
    return [
      NavigationDestination(
        key: _tabKeys[0],
        icon: const Icon(Icons.receipt_long_outlined),
        selectedIcon: const Icon(Icons.receipt_long),
        label: 'BAS',
      ),
      NavigationDestination(
        key: _tabKeys[1],
        icon: const Icon(Icons.list_alt_outlined),
        selectedIcon: const Icon(Icons.list_alt),
        label: 'Records',
      ),
      NavigationDestination(
        key: _tabKeys[2],
        icon: const Icon(Icons.insights_outlined),
        selectedIcon: const Icon(Icons.insights),
        label: 'Reports',
      ),
      NavigationDestination(
        key: _tabKeys[3],
        icon: Badge(
          isLabelVisible: warnCount > 0,
          smallSize: 7,
          backgroundColor: Theme.of(context).colorScheme.error,
          child: const Icon(Icons.settings_outlined),
        ),
        selectedIcon: const Icon(Icons.settings),
        label: 'Settings',
      ),
    ];
  }

  Widget _classicNav(BuildContext context, int warnCount) {
    return Container(
      decoration: BoxDecoration(
        border: Border(
          top: BorderSide(
            color: Theme.of(context).colorScheme.outlineVariant,
            width: 1.0,
          ),
        ),
      ),
      child: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: _select,
        destinations: _destinations(context, warnCount),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final warnCount = widget.controller.warnings.length;
    final steps = _tutorialSteps;
    final step = steps[_tutorialStep.clamp(0, steps.length - 1)];
    final targetRect = _activeTargetRect(step);
    _lastTargetRect = targetRect;
    return NotificationListener<ScrollNotification>(
      onNotification: (notification) {
        if (_tutorialVisible) _scheduleTutorialRectRefresh();
        return false;
      },
      child: Stack(
        children: [
          Scaffold(
            body: IndexedStack(
              index: _index,
              children: [
                BasScreen(
                  controller: widget.controller,
                  onOpenRecords: () => _select(1),
                ),
                RecordsScreen(controller: widget.controller),
                ReportsScreen(controller: widget.controller),
                SettingsScreen(
                  controller: widget.controller,
                  onReplayTutorial: _startTutorial,
                ),
              ],
            ),
            bottomNavigationBar: _classicNav(context, warnCount),
          ),
          if (_tutorialVisible)
            Positioned.fill(
              child: TutorialOverlay(
                key: const Key('tutorial-overlay'),
                step: step,
                stepNumber: _tutorialStep + 1,
                totalSteps: steps.length,
                targetRect: targetRect,
                hintTick: _tutorialHintTick,
                cardKey: _tutorialCardKey,
                onNext: _nextTutorial,
                onBack: _backTutorial,
                onSkip: () => unawaited(_finishTutorial()),
              ),
            ),
        ],
      ),
    );
  }
}
