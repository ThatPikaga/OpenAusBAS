import 'package:material_ui/material_ui.dart';

import '../../core/bas.dart' as bas;
import '../../core/money.dart';
import '../../core/reports.dart' as reports;
import '../../data/app_controller.dart';
import '../../services/sound_service.dart';
import '../categories/categories_sheet.dart';
import '../exporters.dart';
import '../theme/app_theme.dart';
import '../tutorial/tutorial_keys.dart';
import '../widgets/common.dart';
import 'add_transaction_flow.dart';
import 'batch_edit_sheet.dart';
import 'transaction_editor.dart';

class RecordsScreen extends StatefulWidget {
  final AppController controller;

  const RecordsScreen({super.key, required this.controller});

  @override
  State<RecordsScreen> createState() => _RecordsScreenState();
}

class _RecordsScreenState extends State<RecordsScreen> {
  String _kind = 'income';
  int _quarter = 0;
  String _category = '';
  String _search = '';
  bool _filterMode = false;
  reports.RecordSort _sort = reports.RecordSort.date;
  bool _descending = true;
  final Set<int> _selected = {};
  final _searchController = TextEditingController();

  AppController get controller => widget.controller;

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  List<Map<String, Object?>> get _rows => switch (_kind) {
    'income' => controller.income,
    'expenses' => controller.expenses,
    _ => controller.wages,
  };

  String get _kindLabel => switch (_kind) {
    'income' => 'Income',
    'expenses' => 'Expenses',
    _ => 'Wages',
  };

  /// The money columns, first one is the row's main amount. Footer totals use
  /// the same columns, so each total matches what a row shows.
  List<(String, String)> get _moneyColumns => switch (_kind) {
    'income' => const [('Income', 'amount'), ('GST', 'gst')],
    'expenses' => const [
      ('Business cost', 'business_amount'),
      ('GST paid', 'gst'),
    ],
    _ => const [
      ('Total wages', 'wage'),
      ('PAYG', 'payg'),
      ('No ABN', 'no_abn'),
      ('Other', 'other'),
      ('Super', 'superannuation'),
    ],
  };

  /// Rows on screen: period, category and (in filter mode) search applied.
  List<Map<String, Object?>> get _visible {
    final ws = controller.worksheet;
    if (ws == null) return const [];
    return reports.filterRecordRows(
      kind: _kind,
      rows: _rows,
      fyEnd: ws.taxYear,
      quarter: _quarter,
      category: _category,
      search: _filterMode ? _search : '',
      sort: _sort,
      descending: _descending,
    );
  }

  /// A category or filter-mode search narrows the list, so the footer reads
  /// FILTERED. A period alone is still the full total for that period.
  bool get _narrowed =>
      _category.isNotEmpty || (_filterMode && _search.trim().isNotEmpty);

  bool _matchesSearch(Map<String, Object?> row) =>
      _search.trim().isNotEmpty &&
      reports.recordMatchesSearch(_kind, row, _search);

  int _count(String kind) {
    final ws = controller.worksheet;
    if (ws == null) return 0;
    final rows = switch (kind) {
      'income' => controller.income,
      'expenses' => controller.expenses,
      _ => controller.wages,
    };
    return rows.where((row) {
      final q = bas.quarterOf(row['entry_date'], ws.taxYear);
      return q != null && (_quarter == 0 || q == _quarter);
    }).length;
  }

  /// Applies a filter change and drops any selected rows that are no longer
  /// on screen.
  void _change(void Function() change) {
    setState(() {
      change();
      final visible = {for (final row in _visible) asInt(row['id'])};
      _selected.removeWhere((id) => !visible.contains(id));
    });
  }

  void _selectKind(String kind) => setState(() {
    _kind = kind;
    _category = '';
    _search = '';
    _filterMode = false;
    _searchController.clear();
    _selected.clear();
  });

  void _sortBy(reports.RecordSort sort) => _change(() {
    if (sort == _sort) {
      _descending = !_descending;
    } else {
      _sort = sort;
      _descending = sort != reports.RecordSort.category;
    }
  });

  String _sortLabel(reports.RecordSort sort) => switch (sort) {
    reports.RecordSort.date => 'Date',
    reports.RecordSort.category => _kind == 'wages' ? 'Employee' : 'Category',
    reports.RecordSort.amount => 'Amount',
  };

  void _toggleSelected(int id) => _change(() {
    if (!_selected.add(id)) _selected.remove(id);
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final ws = controller.worksheet;
        if (ws == null) {
          return const Scaffold(
            body: EmptyState(
              icon: Icons.folder_off_outlined,
              title: 'No worksheet',
              message: 'Open or create a worksheet first.',
            ),
          );
        }
        final rows = _visible;
        final selectedIds = [
          for (final row in rows)
            if (_selected.contains(asInt(row['id']))) asInt(row['id']),
        ];
        final selecting = selectedIds.isNotEmpty;
        return Scaffold(
          backgroundColor: Theme.of(context).scaffoldBackgroundColor,
          appBar: selecting
              ? _selectionAppBar(context, selectedIds.length)
              : _appBar(context, ws.fy),
          floatingActionButton: selecting
              ? null
              : KeyedSubtree(
                  key: TutorialKeys.recordsAddButton,
                  child: FloatingActionButton(
                    tooltip: 'Add $_kindLabel',
                    onPressed: () => _openAddMenu(context),
                    child: const Icon(Icons.add, size: 26),
                  ),
                ),
          body: Column(
            children: [
              _kindSelector(context),
              KeyedSubtree(
                key: TutorialKeys.recordsPeriodFilter,
                child: _periodRow(),
              ),
              _toolbar(context),
              _searchRow(context),
              Expanded(
                child: rows.isEmpty
                    ? _emptyState()
                    : _groupedList(context, rows, selecting),
              ),
            ],
          ),
          bottomNavigationBar: selecting
              ? _selectionBar(context, selectedIds)
              : _footer(context, rows),
        );
      },
    );
  }

  PreferredSizeWidget _appBar(BuildContext context, String fy) {
    return AppBar(
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Records'),
          Text(
            '$_kindLabel · FY $fy',
            style: context.text.bodySmall!.copyWith(fontSize: 11.5),
          ),
        ],
      ),
      actions: [
        IconButton(
          key: TutorialKeys.recordsCategoriesButton,
          tooltip: 'Categories',
          icon: const Icon(Icons.sell_outlined),
          onPressed: () => showCategoriesSheet(context, controller),
        ),
        PopupMenuButton<String>(
          tooltip: 'Export the rows on screen',
          icon: const Icon(Icons.ios_share_outlined),
          onSelected: (format) => _export(context, format),
          itemBuilder: (context) => const [
            PopupMenuItem(value: 'pdf', child: Text('Export as PDF')),
            PopupMenuItem(value: 'csv', child: Text('Export as CSV')),
            PopupMenuItem(value: 'tsv', child: Text('Export as TSV')),
          ],
        ),
      ],
    );
  }

  PreferredSizeWidget _selectionAppBar(BuildContext context, int count) {
    return AppBar(
      leading: IconButton(
        tooltip: 'Cancel selection',
        icon: const Icon(Icons.close),
        onPressed: () => setState(() => _selected.clear()),
      ),
      title: Text('$count selected'),
    );
  }

  /// One "add" button with the quickest route first: scan a receipt, or type
  /// it in. Income and wage tabs go straight to the editor. Shared with the
  /// BAS home tab quick actions.
  Future<void> _openAddMenu(BuildContext context) =>
      openAddTransactionFlow(context, controller, kind: _kind);

  Future<void> _export(BuildContext context, String format) async {
    final rows = _visible;
    final quarter = _quarter == 0 ? null : _quarter;
    try {
      if (format == 'pdf') {
        await shareRecordsPdf(
          controller,
          _kind,
          rows: rows,
          quarter: quarter,
          search: _filterMode ? _search : '',
        );
      } else {
        await shareRecordsTable(
          controller,
          _kind,
          rows: rows,
          quarter: quarter,
          format: format == 'tsv'
              ? reports.TableFormat.tsv
              : reports.TableFormat.csv,
        );
      }
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.toString())));
      }
    }
  }

  Future<void> _deleteSelected(BuildContext context, List<int> ids) async {
    final count = ids.length;
    final ok = await showConfirmDialog(
      context,
      title: 'Delete $count ${count == 1 ? 'row' : 'rows'}?',
      message:
          'The rows are removed from this worksheet. A timestamped '
          'backup of the file is made first.',
    );
    if (!ok || !context.mounted) return;
    try {
      controller.deleteTransactions(_kind, ids);
      controller.playSound(AppSound.delete);
      setState(() => _selected.clear());
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('$count deleted · backup kept')));
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.toString())));
      }
    }
  }

  Future<void> _editSelected(BuildContext context, List<int> ids) async {
    final applied = await showBatchEditSheet(
      context,
      controller,
      kind: _kind,
      rowIds: ids,
    );
    if (applied == true && mounted) setState(() => _selected.clear());
  }

  Widget _kindSelector(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
      child: Row(
        children: [
          for (final kind in ['income', 'expenses', 'wages'])
            Expanded(
              child: Padding(
                padding: const EdgeInsets.only(right: 7),
                child: KeyedSubtree(
                  key: switch (kind) {
                    'income' => TutorialKeys.recordsKindIncome,
                    'expenses' => TutorialKeys.recordsKindExpenses,
                    _ => TutorialKeys.recordsKindWages,
                  },
                  child: Material(
                    color: kind == _kind
                        ? context.scheme.primary
                        : context.scheme.surface,
                    borderRadius: BorderRadius.circular(12),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(12),
                      onTap: () => _selectKind(kind),
                      child: Container(
                        padding: const EdgeInsets.symmetric(vertical: 9),
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(
                            color: kind == _kind
                                ? Colors.transparent
                                : context.scheme.outlineVariant,
                          ),
                        ),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              switch (kind) {
                                'income' => 'Income',
                                'expenses' => 'Expenses',
                                _ => 'Wages',
                              },
                              style: context.text.labelMedium!.copyWith(
                                fontWeight: FontWeight.w800,
                                color: kind == _kind
                                    ? context.scheme.onPrimary
                                    : context.scheme.onSurface,
                              ),
                            ),
                            const SizedBox(width: 5),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 5,
                                vertical: 1,
                              ),
                              decoration: BoxDecoration(
                                color: kind == _kind
                                    ? context.scheme.onPrimary.withValues(
                                        alpha: 0.18,
                                      )
                                    : context.tint.sunken,
                                borderRadius: BorderRadius.circular(6),
                              ),
                              child: Text(
                                '${_count(kind)}',
                                style: context.text.labelSmall!.copyWith(
                                  fontSize: 9.5,
                                  letterSpacing: 0,
                                  color: kind == _kind
                                      ? context.scheme.onPrimary
                                      : context.scheme.onSurfaceVariant,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _periodRow() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: Row(
        children: [
          Expanded(
            child: SegmentedButton<int>(
              showSelectedIcon: false,
              segments: const [
                ButtonSegment(value: 0, label: Text('All')),
                ButtonSegment(value: 1, label: Text('Q1')),
                ButtonSegment(value: 2, label: Text('Q2')),
                ButtonSegment(value: 3, label: Text('Q3')),
                ButtonSegment(value: 4, label: Text('Q4')),
              ],
              selected: {_quarter},
              onSelectionChanged: (selection) =>
                  _change(() => _quarter = selection.first),
            ),
          ),
        ],
      ),
    );
  }

  Widget _toolbar(BuildContext context) {
    final options = reports.recordTitles(_kind, _rows);
    final value = options.contains(_category) ? _category : '';
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 4, 0),
      child: Row(
        children: [
          Expanded(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: _category.isEmpty
                      ? context.scheme.outlineVariant
                      : context.scheme.primary,
                ),
              ),
              child: DropdownButtonHideUnderline(
                child: DropdownButton<String>(
                  isExpanded: true,
                  value: value,
                  items: [
                    DropdownMenuItem(
                      value: '',
                      child: Text(
                        _kind == 'wages' ? 'All employees' : 'All categories',
                      ),
                    ),
                    for (final name in options)
                      DropdownMenuItem(
                        value: name,
                        child: Text(name, overflow: TextOverflow.ellipsis),
                      ),
                  ],
                  onChanged: (name) => _change(() => _category = name ?? ''),
                ),
              ),
            ),
          ),
          PopupMenuButton<reports.RecordSort>(
            tooltip: 'Sort',
            icon: const Icon(Icons.sort),
            onSelected: _sortBy,
            itemBuilder: (context) => [
              for (final sort in reports.RecordSort.values)
                PopupMenuItem(
                  value: sort,
                  child: Row(
                    children: [
                      Expanded(child: Text(_sortLabel(sort))),
                      if (sort == _sort)
                        Icon(
                          _descending
                              ? Icons.arrow_downward
                              : Icons.arrow_upward,
                          size: 16,
                        ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _searchRow(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 6, 8, 0),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: _searchController,
              onChanged: (value) => _change(() => _search = value),
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: 'Search ${_kindLabel.toLowerCase()}',
                prefixIcon: const Icon(Icons.search, size: 20),
                suffixIcon: _search.isEmpty
                    ? null
                    : IconButton(
                        tooltip: 'Cancel search',
                        icon: const Icon(Icons.close, size: 18),
                        onPressed: () => _change(() {
                          _searchController.clear();
                          _search = '';
                          _filterMode = false;
                        }),
                      ),
                isDense: true,
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 12,
                ),
              ),
            ),
          ),
          IconButton(
            key: TutorialKeys.recordsFilterButton,
            tooltip: _filterMode ? 'Showing matches only' : 'Show matches only',
            isSelected: _filterMode,
            onPressed: () => _change(() => _filterMode = !_filterMode),
            icon: const Icon(Icons.filter_alt_outlined),
            selectedIcon: const Icon(Icons.filter_alt),
          ),
        ],
      ),
    );
  }

  Widget _emptyState() {
    final none = _rows.isEmpty;
    return EmptyState(
      icon: none ? Icons.list_alt_outlined : Icons.search_off,
      title: none ? 'No $_kindLabel yet' : 'Nothing matches',
      message: none
          ? 'Tap + to add your first row and the BAS works itself out.'
          : 'Try another period, category or search.',
    );
  }

  /// Totals of the rows on screen, always visible above the bottom edge.
  Widget _footer(BuildContext context, List<Map<String, Object?>> rows) {
    return Material(
      color: context.scheme.surface,
      child: SafeArea(
        top: false,
        child: Container(
          padding: const EdgeInsets.fromLTRB(16, 9, 16, 9),
          decoration: BoxDecoration(
            border: Border(
              top: BorderSide(color: context.scheme.outlineVariant),
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Text(
                    _narrowed ? 'FILTERED' : 'TOTAL',
                    style: context.text.labelSmall!.copyWith(
                      fontWeight: FontWeight.w800,
                      letterSpacing: 0.8,
                      color: context.scheme.primary,
                    ),
                  ),
                  const Spacer(),
                  Text(
                    'ITEMS: ${rows.length}',
                    style: context.text.labelSmall!.copyWith(
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.4,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  for (final (label, key) in _moneyColumns)
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          Text(
                            label.toUpperCase(),
                            style: context.text.labelSmall!.copyWith(
                              fontSize: 9.5,
                              letterSpacing: 0.4,
                              color: context.scheme.onSurfaceVariant,
                            ),
                          ),
                          FittedBox(
                            fit: BoxFit.scaleDown,
                            child: Text(
                              money(_sumOf(rows, key)),
                              style: moneyStyle(
                                context,
                                size: 13,
                                weight: FontWeight.w800,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  double _sumOf(List<Map<String, Object?>> rows, String key) =>
      rows.fold(0.0, (sum, row) => sum + reports.recordMoney(row, key));

  /// Shown instead of the totals while rows are selected.
  Widget _selectionBar(BuildContext context, List<int> ids) {
    final count = ids.length;
    return Material(
      color: context.scheme.surface,
      child: SafeArea(
        top: false,
        child: Container(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
          decoration: BoxDecoration(
            border: Border(
              top: BorderSide(color: context.scheme.outlineVariant),
            ),
          ),
          child: Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => _deleteSelected(context, ids),
                  icon: const Icon(Icons.delete_outline, size: 18),
                  label: Text('Delete $count'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: context.scheme.error,
                  ),
                ),
              ),
              if (_kind != 'wages') ...[
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => _editSelected(context, ids),
                    icon: const Icon(Icons.edit_outlined, size: 18),
                    label: Text('Edit $count'),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _groupedList(
    BuildContext context,
    List<Map<String, Object?>> rows,
    bool selecting,
  ) {
    final byDate = _sort == reports.RecordSort.date;
    final groups = <String, List<Map<String, Object?>>>{};
    for (final row in rows) {
      final key = byDate ? _monthKey(row) : '';
      groups.putIfAbsent(key, () => []).add(row);
    }
    final keys = groups.keys.toList();
    return ListView.builder(
      padding: const EdgeInsets.fromLTRB(16, 2, 16, 12),
      itemCount: keys.length,
      itemBuilder: (context, index) {
        final key = keys[index];
        final group = groups[key]!;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (byDate)
              _monthHeader(context, key, group, index)
            else
              SizedBox(height: index == 0 ? 6 : 12),
            ClipRRect(
              borderRadius: BorderRadius.circular(18),
              child: SectionCard(
                padding: EdgeInsets.zero,
                radius: 18,
                child: Column(
                  children: [
                    for (var i = 0; i < group.length; i++) ...[
                      if (index == 0 && i == 0)
                        KeyedSubtree(
                          key: TutorialKeys.recordsFirstRow,
                          child: _rowTile(context, group[i], selecting),
                        )
                      else
                        _rowTile(context, group[i], selecting),
                      if (i < group.length - 1) const DividerLine(),
                    ],
                  ],
                ),
              ),
            ),
          ],
        );
      },
    );
  }

  String _monthKey(Map<String, Object?> row) {
    final date = bas.parseLooseDate(row['entry_date']);
    return date == null
        ? 'unknown'
        : '${date.year}-${date.month.toString().padLeft(2, '0')}';
  }

  Widget _monthHeader(
    BuildContext context,
    String key,
    List<Map<String, Object?>> rows,
    int index,
  ) {
    final date = key == 'unknown' ? null : DateTime.parse('$key-01');
    final total = _sumOf(rows, _moneyColumns.first.$2);
    return Padding(
      padding: EdgeInsets.fromLTRB(4, index == 0 ? 6 : 16, 4, 8),
      child: Row(
        children: [
          Text(
            date == null ? 'No date' : monthYear(bas.isoDate(date)),
            style: context.text.titleMedium!.copyWith(fontSize: 13.5),
          ),
          const Spacer(),
          Text(
            '${rows.length} · ${money(total)}',
            style: context.text.bodySmall!.copyWith(fontSize: 11),
          ),
        ],
      ),
    );
  }

  Widget _rowTile(
    BuildContext context,
    Map<String, Object?> row,
    bool selecting,
  ) {
    final id = asInt(row['id']);
    final selected = _selected.contains(id);
    final highlighted = !selected && _matchesSearch(row);
    final name = reports.recordTitle(_kind, row);
    final columns = _moneyColumns;
    final amount = reports.recordMoney(row, columns.first.$2);
    final notes = (row['notes'] ?? '').toString().trim();
    final detail = [
      shortDate(row['entry_date'].toString()),
      switch (_kind) {
        'income' => (row['income_type'] ?? '').toString(),
        'expenses' =>
          '${asDouble(row['business_use'], 100).toStringAsFixed(0)}% business',
        _ => '',
      },
      if (_kind == 'expenses' && controller.hasAttachment(id))
        'receipt attached',
    ].where((part) => part.isNotEmpty).join('  ·  ');
    final secondary = [
      for (final (label, key) in columns.skip(1))
        '$label ${money(reports.recordMoney(row, key))}',
    ].join('  ·  ');
    final scheme = context.scheme;
    return Material(
      color: selected
          ? scheme.primaryContainer
          : highlighted
          ? scheme.primaryContainer.withValues(alpha: 0.35)
          : scheme.surface,
      child: InkWell(
        onTap: () => selecting
            ? _toggleSelected(id)
            : showTxnEditor(context, controller, kind: _kind, row: row),
        onLongPress: () => _toggleSelected(id),
        child: Padding(
          padding: EdgeInsets.fromLTRB(selecting ? 10 : 14, 10, 14, 10),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (selecting)
                Padding(
                  padding: const EdgeInsets.only(right: 10, top: 1),
                  child: Icon(
                    selected ? Icons.check_circle : Icons.radio_button_off,
                    size: 20,
                    color: selected ? scheme.primary : scheme.outline,
                  ),
                ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      name.isEmpty
                          ? (_kind == 'wages'
                                ? '[no employee]'
                                : '[no category]')
                          : name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: context.text.bodyMedium!.copyWith(
                        fontWeight: FontWeight.w700,
                        fontSize: 13.5,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      detail,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: context.text.bodySmall!.copyWith(fontSize: 11.2),
                    ),
                    if (notes.isNotEmpty)
                      Text(
                        notes,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: context.text.bodySmall!.copyWith(
                          fontSize: 11.2,
                          fontStyle: FontStyle.italic,
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    money(amount),
                    style: moneyStyle(
                      context,
                      size: 14,
                      weight: FontWeight.w800,
                      color: _kind == 'income'
                          ? context.tint.ok
                          : scheme.onSurface,
                    ),
                  ),
                  const SizedBox(height: 2),
                  if (secondary.isNotEmpty)
                    Text(
                      secondary,
                      style: context.text.bodySmall!.copyWith(fontSize: 10.3),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
