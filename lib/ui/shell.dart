import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../data/app_controller.dart';
import '../services/sound_service.dart';
import 'records/transaction_editor.dart';
import 'home/bas_screen.dart';
import 'records/records_screen.dart';
import 'reports/reports_screen.dart';
import 'settings/settings_screen.dart';
import 'tutorial/tutorial_overlay.dart';

class AppShell extends StatefulWidget {
  final AppController controller;

  const AppShell({super.key, required this.controller});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _index = 0;

  final List<GlobalKey> _tabKeys = List.generate(
    4,
    (i) => GlobalKey(debugLabel: 'nav-tab-$i'),
  );
  bool _tutorialVisible = false;
  bool _tutorialClosing = false;
  int _tutorialStep = 0;

  List<TutorialStep> get _tutorialSteps => [
    const TutorialStep(
      chapter: 'Getting started & worksheets',
      title: 'Welcome to OpenAusBAS',
      body:
          'This guided tour walks through every part of the app in eleven short '
          'chapters. Use Next and Back to move around, review the progress and '
          'chapter label at the top of each card, or tap Skip to close it. You '
          'can replay the whole tour whenever you like from Settings → '
          'Tutorial. Your books and receipts stay on this device unless you '
          'choose to connect cloud backup.',
    ),
    TutorialStep(
      chapter: 'Getting started & worksheets',
      title: 'Your BAS home',
      body:
          'The BAS tab opens on the current worksheet. The header shows the '
          'business name, financial year and selected period; tap it to switch '
          'worksheets. The Annual, Q1–Q4 and Monthly chips choose the period. '
          'Monthly opens a read-only month-by-month GST and PAYG summary that '
          'can be shared as a PDF. Below them sit the due date, the Income / '
          'Expense / Wage quick-add buttons, smart checks and the BAS cards. '
          'The PDF, CSV and TSV buttons at the bottom export the period on '
          'screen, and the share icon at the top adds a text summary, Copy '
          'summary and the .qbs file.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'Getting started & worksheets',
      title: 'Worksheets and financial years',
      body:
          'A worksheet represents one business for one financial year ending '
          '30 June. Open the worksheet picker from the BAS title or Settings '
          'to switch, duplicate a worksheet into the next year, or delete one '
          '(a timestamped backup is made first). New worksheets ask for the '
          'business name, optional ABN (the ATO checksum is validated as you '
          'type), financial year, GST rate and whether to copy categories from '
          'the latest worksheet. A .qbs file can hold several worksheets and '
          'even several businesses.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'Categories & employees',
      title: 'Categories, employees and the chart of accounts',
      body:
          'Open Categories from the Records toolbar or add the missing '
          'Australian chart of accounts from Settings. The Categories sheet '
          'has Income, Expenses and Staff tabs, a search box, and add, edit, '
          'delete and rename controls. Renaming a category also updates the '
          'rows already filed under it. Each category stores whether it '
          'includes GST and a default business-use percentage; each employee '
          'stores a superannuation rate. You can also type a new category or '
          'employee while adding a row, and duplicates prompt for '
          'confirmation first.',
      tabIndex: 3,
      targetKey: _tabKeys[3],
    ),
    TutorialStep(
      chapter: 'Income, expenses & receipts',
      title: 'Adding income',
      body:
          'Add income from the BAS quick action or the Records + button. The '
          'Amount is the GST-inclusive price charged. Pick an income category '
          'from the searchable list, then choose the GST treatment: Income '
          'with GST (GST is 1/11th of the amount and goes to 1A), GST-Free '
          'Income (no GST; included in G3) or Export Income (no GST; included '
          'in G2). The preview shows the GST and net amount. Choose the date '
          '(the form warns if it falls outside the financial year and shows '
          'which quarter it lands in), add optional notes such as an invoice '
          'number, then Add income or Save & add another. Matching rows '
          'trigger a possible-duplicate confirmation.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'Income, expenses & receipts',
      title: 'Adding expenses and business use',
      body:
          'Expenses capture what you bought. Choose an expense type: '
          'Non-Capital Expense (everyday costs reported at G11), Capital '
          'Expense (assets reported at G10) or GST-Free Expense (no GST '
          'credit). Enter the GST-inclusive amount, choose a category, then '
          'set Business use with the slider or percentage field; only that '
          'share counts towards G10/G11 and the 1B GST credit. The preview '
          'shows the business cost and claimable GST. Pick the date, add '
          'notes, and save. Business-use defaults can be set on each category '
          'and are prefilled for receipts.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'Income, expenses & receipts',
      title: 'Scanning receipts on the device',
      body:
          'Choose Expense, then Scan a receipt (from the BAS quick actions or the '
          'Records + button). Take a photo or pick one from your library. The photo is '
          'read on the device — ML Kit on Android, Tesseract in the browser — '
          'then checked line by line. The review screen lets you correct the '
          'merchant, date, total, category suggestion and alternatives, '
          'expense type, business-use percentage, notes and GST (including a '
          'warning when the printed GST does not match 1/11th). Toggle whether '
          'to keep the photo, resolve any duplicate warning, and nothing is '
          'saved until you tap Add expense. To view, replace or attach a photo '
          'to an existing expense later, long-press that row in Records.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'Income, expenses & receipts',
      title: 'Repeating entries',
      body:
          'Income, expense and wage forms have Repeats: Never, Daily, Weekly '
          'or Monthly. Never adds one entry, and Repeats Every and Repeats '
          'Until stay blank. Choosing a frequency fills Repeats Every with its '
          'choices (1 to 7 Days, Week to 6 Weeks, or Month to 6 Months) and '
          'opens the Repeats Until calendar, which is a date picker. Add creates '
          'one entry on each date, up to 500, and the button shows how many. '
          'Each date is checked for a possible duplicate, and you can skip any. '
          'Repeats only apply to new entries; editing one entry never repeats it.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'Wages & super',
      title: 'Wages, PAYG withholding and super',
      body:
          'Add a wage from the BAS quick action or Records. Choose or create '
          'an employee, enter the gross Wage, the PAYG withheld amount and '
          'pick the withheld type: PAYG Tax Withheld (counts toward W2), '
          'Withheld No ABN (counts toward W4, for a payee who gave no ABN) or '
          'Withheld Other (counts toward W3). Superannuation is suggested '
          'automatically at the ATO rate for the financial year but you can '
          'overwrite it, and the total cost shows wage plus super. Add the '
          'date and notes. Wages feed W1 (total salary and wages), W2, W4 and '
          'W3, and W5 is the total withheld (W2 + W4 + W3). Records splits the '
          'withholding into PAYG, Withheld No ABN and Withheld Other columns. '
          'A super estimate card appears on the BAS home screen.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'Reporting option, sales and purchases',
      body:
          'The Reporting option card sets the GST option for the selected '
          'quarter. Option 1, Calculate GST and report quarterly, is the '
          'default: the GST card lists G1 Total sales (income is stored with '
          'GST included, so G1 always includes GST), G2 Export sales, G3 Other '
          'GST-free sales, G10 Capital purchases and G11 Non-capital purchases. '
          'Option 2, Calculate GST quarterly, report annually, hides those lines '
          'and explains the annual GST report you also lodge. Option 3, Pay GST '
          'instalment amount quarterly, shows G21 GST instalment, OR G22 Est. GST '
          'for year, G23 Varied amount (leave it blank and it is worked out from '
          'G22: 25, 50, 75 or 100 percent of the year less earlier instalments; '
          'the ? button shows the formula) and G24 Reason code for variation '
          '(22 to 26). Tap Save to keep the quarter\'s G21 to G24. Under option 3, '
          '1A reads GST Instalment and 1B is left blank. 1A on option 1 is the GST '
          'inside G1 − G2 − G3, normally one eleventh. The annual view is read-only.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'My BAS Form and the monthly summary',
      body:
          'My BAS Form picks the form you lodge: Show All Options, Simpler BAS, '
          'or Form A, C, D, F, U, V, W or X. The choice is saved with the '
          'worksheet and the BAS screen hides the labels that form does not use. '
          'Hidden amounts still count in the totals, and a note lists any that '
          'are not zero. The BAS PDF leaves the hidden fields out too. Monthly '
          'opens a July to June view: pick a month, read its GST Summary and '
          'PAYG Withholding cards, then Export PDF for that month. Monthly '
          'figures are a guide for businesses that report monthly. They are not '
          'part of the quarterly BAS, so add them to your own BAS by hand.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'PAYG, the summaries and amounts you edit',
      body:
          'The PAYG card shows W1 Total salary and wages, W2 Amounts withheld '
          'from W1, W4 Withheld with no ABN quoted (from Withheld No ABN rows, '
          'plus any amount entered for the quarter), W3 Other amounts withheld '
          'and W5 Total withheld (W2 + W4 + W3). The '
          'two summary cards hold the rest. Amounts you owe are 1A, 1C, 1E, 4 '
          '(W5), 5A, 6A, 7 and 7C; amounts the ATO owes you are 1B, 1D, 1F, '
          '5B, 6B and 7D. Tap a row with the pencil to enter its amount for '
          'the selected quarter. 5A opens the PAYG instalment settings: enter '
          'T7 from the ATO, or a varied T8 or T9 (5A uses T9, then T8, then '
          'T7), and the reason code T4. Other ATO labels holds every label, '
          'the PAYG method T1–T11 and the GST instalments G21 to G23. 8A adds '
          'the amounts you owe and 8B the amounts the ATO owes you.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'BAS labels & lodging',
      title: 'Payment, checks, sharing and the lodging disclaimer',
      body:
          'The payment card answers whether 8A is more than 8B and shows 9 as '
          'the amount owing to the ATO or the refund, with the workings for 8A, '
          '8B and 9 underneath. Smart checks flag GST anomalies, repeating '
          'bills, missing categories and empty quarters. The PDF, CSV and TSV '
          'buttons export the period on screen; the share icon also offers a '
          'plain-text summary, Copy summary and the .qbs file. The PDF names the '
          'BAS form and GST option, and its footer carries the OpenAusBAS version. '
          'The footer records which ATO rate table was used: while the rates '
          'check runs it shows progress, and then ✓ Up to Date once the table is '
          'current. OpenAusBAS only calculates '
          'from your .qbs data: it does not lodge a BAS, give tax advice or '
          'send anything to the ATO. Always check every figure against the ATO '
          'or your accountant before submitting.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'Data health',
      title: 'Keeping the data healthy',
      body:
          'Open Data health from the warning banner, the quality card at '
          'the bottom of the BAS tab, or Settings → Data health. It confirms '
          'whether annual figures equal the four quarters, lists rows with '
          'missing dates, categories or employees, negative amounts, zero '
          'business use, out-of-year dates, invalid ABNs or GST that is not '
          'one eleventh, shows the superannuation estimate, and links straight '
          'to backups. Tap a GST check to jump to the expense that caused it. '
          'No problems found is a good moment to take a backup before lodging.',
      tabIndex: 0,
      targetKey: _tabKeys[0],
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Reports, PDF, CSV and TSV exports',
      body:
          'The Reports tab switches between Income, Expenses, Wages, Super '
          'and P&L, each with a summary card, a Month / Quarter / Year '
          'selector and a mode of Inc GST, Ex GST or GST only (With tax, '
          'Without tax or Tax only for wages). Profit & loss shows income '
          'minus expenses excluding GST; Super shows superannuation recorded '
          'on wages. Swipe the table sideways to see every period. The share '
          'icon exports the current report as a formatted PDF, CSV or TSV. '
          'Records also has Export this list as PDF, CSV or TSV in its menu, and '
          'BAS/backup screens can share their own files.',
      tabIndex: 2,
      targetKey: _tabKeys[2],
    ),
    TutorialStep(
      chapter: 'Reports & exports',
      title: 'Sharing, PDF/CSV/TSV exports and .qbs copies',
      body:
          'There are several ways to take your figures with you. On the BAS '
          'tab, the PDF, CSV and TSV buttons export every label code and amount '
          'for the period on screen, and the share icon offers a plain-text '
          'summary, copying the summary, or sharing the whole .qbs file. '
          'Reports has a share button for the current table as PDF, CSV or '
          'TSV, and Records has Export this list as PDF, CSV or TSV in '
          'its menu (PDF follows the selected kind, quarter and search), and '
          'Settings → Data can share a data file or a backup. On Android this '
          'opens the share sheet; in the browser it downloads the file. PDF is '
          'ready to print or send, CSV and TSV open in any spreadsheet, and a .qbs '
          'copy can be imported into OpenAusBAS here, on another device, or '
          'in the desktop companion.',
      tabIndex: 2,
      targetKey: _tabKeys[2],
    ),
    TutorialStep(
      chapter: 'Records',
      title: 'Finding, editing and deleting rows',
      body:
          'The Records tab lists Income, Expenses and Wages with counts. '
          'Search by category, employee, note, date or amount and filter with '
          'the All year / Q1–Q4 chips; the summary shows the number of entries '
          'and their total. Rows are grouped by month. Tap a row to edit it, '
          'or swipe left to delete after confirmation — a timestamped backup '
          'is made before every change. Use the + button for the shared '
          'expense scan-or-type flow, the tag icon for Categories, and the '
          'share icon to export the current list as PDF (following kind, quarter '
          'and search), CSV or TSV.',
      tabIndex: 1,
      targetKey: _tabKeys[1],
    ),
    TutorialStep(
      chapter: 'Cloud sync & backups',
      title: 'Data files, backups and imports',
      body:
          'Settings → Data is your safety net. Data files lists every .qbs '
          'in the app and lets you open, share, delete or import one. Backups '
          'holds automatic snapshots made before the first change and before '
          'restores, plus Back up now for a manual SQLite snapshot; restore a '
          'backup with one tap and the current file is copied aside first. '
          'Share a copy of this file sends the .qbs to your downloads, '
          'accountant or another device. Import a .qbs file validates it '
          'before making it active. Keep a copy somewhere real: clearing '
          'browser or app storage removes local files.',
      tabIndex: 3,
      targetKey: _tabKeys[3],
    ),
    TutorialStep(
      chapter: 'Cloud sync & backups',
      title: 'Optional Google Drive sync',
      body:
          'Settings → Cloud backup is off until you tap Sign in with Google '
          'and allow Drive app-data access. Connected devices using the same '
          'Google account and OAuth project as OpenAusBAS-Desktop share one '
          'hidden file, openausbas-sync.qbs, in your own Drive appDataFolder; '
          'there is no OpenAusBAS server or account. With Auto sync on, the '
          'app pulls when it opens and uploads shortly after edits. Sync now '
          'runs a full check, and Disconnect removes the token and stops sync '
          'without touching local books. If both sides changed, both are '
          'kept and the losing copy becomes a timestamped conflict backup in '
          'Backups. Tokens stay on this device.',
      tabIndex: 3,
      targetKey: _tabKeys[3],
    ),
    TutorialStep(
      chapter: 'Settings & updates',
      title: 'Appearance, rates, browser and about',
      body:
          'Settings starts with the current worksheet card and New / '
          'Worksheets buttons. Under Appearance choose System, Light or Dark '
          'and toggle Sound effects; the classic layout and rounded cards are '
          'used everywhere. ATO rates shows the GST and super rate table, '
          'when it was last checked and a Check for updates button that '
          'downloads the rate table; it also checks quietly on launch. On the '
          'web, This browser '
          'handles installing to the home screen and shows where storage '
          'lives. About has this Tutorial replay, the version, source code, '
          'legal disclaimer and ATO guidance link. Hosted web builds also '
          'check version.json and prompt New version available with Later or '
          'Update, which refreshes the service worker and caches.',
      tabIndex: 3,
      targetKey: _tabKeys[3],
    ),
    const TutorialStep(
      chapter: 'All set',
      title: 'All set',
      body:
          'That is the full tour. Remember: your data stays on this device '
          'unless you connect Google Drive backup, every edit makes a backup, '
          'and .qbs files can be exported or imported at any time. Replay this '
          'tour from Settings → Tutorial whenever you want a refresher. Tap '
          'Done to start bookkeeping.',
    ),
  ];

  @override
  void initState() {
    super.initState();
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

  void _select(int value) {
    widget.controller.playSound(AppSound.tap);
    setState(() => _index = value);
  }

  void _startTutorial() {
    setState(() {
      _tutorialStep = 0;
      _tutorialClosing = false;
      _tutorialVisible = true;
    });
  }

  void _goToTutorialStep(int step) {
    final steps = _tutorialSteps;
    final next = step.clamp(0, steps.length - 1);
    final tab = steps[next].tabIndex;
    setState(() {
      _tutorialStep = next;
      if (tab != null) _index = tab;
    });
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
    return Stack(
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
              targetRect: _rectFor(step.targetKey),
              onNext: _nextTutorial,
              onBack: _backTutorial,
              onSkip: () => unawaited(_finishTutorial()),
            ),
          ),
      ],
    );
  }
}
