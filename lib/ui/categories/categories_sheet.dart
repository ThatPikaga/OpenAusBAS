import 'package:material_ui/material_ui.dart';

import '../../core/money.dart';
import '../../data/app_controller.dart';
import '../../services/sound_service.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

Future<void> showCategoriesSheet(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => _CategoriesSheet(controller: controller),
  );
}

class _CategoriesSheet extends StatefulWidget {
  final AppController controller;

  const _CategoriesSheet({required this.controller});

  @override
  State<_CategoriesSheet> createState() => _CategoriesSheetState();
}

class _CategoriesSheetState extends State<_CategoriesSheet> {
  String _type = 'INCOME';
  final _searchCtrl = TextEditingController();
  String _query = '';

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  List<Map<String, Object?>> _filter(List<Map<String, Object?>> all) {
    final q = _query.trim().toLowerCase();
    if (q.isEmpty) return all;
    return [
      for (final category in all)
        if ((category['category'] ?? '').toString().toLowerCase().contains(q))
          category,
    ];
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final all = widget.controller.categoriesOf(_type);
        final categories = _filter(all);
        final hasQuery = _query.trim().isNotEmpty;
        final label = switch (_type) {
          'INCOME' => 'Income',
          'EXPENSE' => 'Expenses',
          _ => 'Employees',
        };
        return SheetBody(
          children: [
            SheetHeader(
              'Categories',
              subtitle:
                  'Rename here and this worksheet’s rows are renamed too.',
              trailing: IconButton(
                icon: const Icon(Icons.close),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'INCOME', label: Text('Income')),
                ButtonSegment(value: 'EXPENSE', label: Text('Expenses')),
                ButtonSegment(value: 'EMPLOYEE', label: Text('Staff')),
              ],
              selected: {_type},
              showSelectedIcon: false,
              onSelectionChanged: (value) => setState(() {
                _type = value.first;
                _query = '';
                _searchCtrl.clear();
              }),
            ),
            const SizedBox(height: 12),
            TextField(
              key: const Key('categories-search'),
              controller: _searchCtrl,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: 'Search ${label.toLowerCase()}',
                prefixIcon: const Icon(Icons.search, size: 20),
                suffixIcon: _query.isEmpty
                    ? null
                    : IconButton(
                        tooltip: 'Clear search',
                        icon: const Icon(Icons.close, size: 18),
                        onPressed: () {
                          _searchCtrl.clear();
                          setState(() => _query = '');
                        },
                      ),
              ),
              onChanged: (value) => setState(() => _query = value),
            ),
            const SizedBox(height: 14),
            if (categories.isEmpty)
              EmptyState(
                icon: hasQuery ? Icons.search_off : Icons.sell_outlined,
                title: hasQuery ? 'No categories match' : 'No $label yet',
                message: hasQuery
                    ? 'Try another name or clear the search.'
                    : 'Add one below, or type a new name when you add a row.',
              ),
            for (final category in categories)
              _CategoryTile(
                category: category,
                controller: widget.controller,
                onEdit: () => _edit(category, isNew: false),
                onDelete: () => _delete(category),
              ),
            const SizedBox(height: 10),
            FilledButton.icon(
              onPressed: () => _edit(null, isNew: true),
              icon: const Icon(Icons.add, size: 19),
              label: Text(
                'New ${_type == 'EMPLOYEE' ? 'employee' : 'category'}',
              ),
            ),
          ],
        );
      },
    );
  }

  Future<void> _delete(Map<String, Object?> category) async {
    final name = (category['category'] ?? '').toString();
    final ok = await showConfirmDialog(
      context,
      title: 'Delete "$name"?',
      message:
          'The category is removed from this worksheet. Existing rows keep the '
          'text "$name" until you edit them.',
    );
    if (!ok) return;
    try {
      widget.controller.deleteCategory(asInt(category['_rowid']));
      widget.controller.playSound(AppSound.delete);
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.toString())));
      }
    }
  }

  Future<void> _edit(
    Map<String, Object?>? category, {
    required bool isNew,
  }) async {
    final name = TextEditingController(
      text: category?['category']?.toString() ?? '',
    );
    var includesGst =
        (category?['includes_gst']?.toString().toUpperCase() == 'TRUE') ||
        category == null;
    var businessUse = asDouble(
      category?['business_use'],
      100,
    ).clamp(0, 100).toDouble();
    var superPercent = _type == 'EMPLOYEE'
        ? (asDouble(category?['super_percent'], 12) > 1
              ? asDouble(category?['super_percent'], 12)
              : asDouble(category?['super_percent'], 0.12) * 100)
        : 12.0;
    if (superPercent <= 0) superPercent = 12;

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) {
          return AlertDialog(
            title: Text(
              isNew
                  ? 'New ${_type == 'EMPLOYEE' ? 'employee' : 'category'}'
                  : 'Edit category',
            ),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  TextField(
                    controller: name,
                    autofocus: isNew,
                    textCapitalization: TextCapitalization.words,
                    decoration: const InputDecoration(labelText: 'Name'),
                    onChanged: (_) => setDialogState(() {}),
                  ),
                  if (_type != 'EMPLOYEE') ...[
                    SwitchListTile.adaptive(
                      value: includesGst,
                      onChanged: (value) =>
                          setDialogState(() => includesGst = value),
                      contentPadding: EdgeInsets.zero,
                      title: Text(
                        'Includes GST',
                        style: Theme.of(ctx).textTheme.bodyMedium,
                      ),
                      subtitle: Text(
                        includesGst
                            ? 'GST is worked out from the amount.'
                            : 'Shown as GST-free in reports and the BAS.',
                        style: Theme.of(ctx).textTheme.bodySmall,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Default business use',
                      style: Theme.of(ctx).textTheme.labelMedium,
                    ),
                    Row(
                      children: [
                        Expanded(
                          child: Slider(
                            value: businessUse,
                            min: 0,
                            max: 100,
                            divisions: 20,
                            onChanged: (value) =>
                                setDialogState(() => businessUse = value),
                          ),
                        ),
                        SizedBox(
                          width: 52,
                          child: Text(
                            '${businessUse.toStringAsFixed(0)}%',
                            textAlign: TextAlign.right,
                            style: Theme.of(ctx).textTheme.bodyMedium,
                          ),
                        ),
                      ],
                    ),
                  ] else ...[
                    const SizedBox(height: 8),
                    Text(
                      'Superannuation rate',
                      style: Theme.of(ctx).textTheme.labelMedium,
                    ),
                    Row(
                      children: [
                        Expanded(
                          child: Slider(
                            value: superPercent.clamp(0, 20),
                            min: 0,
                            max: 20,
                            divisions: 40,
                            onChanged: (value) =>
                                setDialogState(() => superPercent = value),
                          ),
                        ),
                        SizedBox(
                          width: 52,
                          child: Text(
                            '${superPercent.toStringAsFixed(1)}%',
                            textAlign: TextAlign.right,
                            style: Theme.of(ctx).textTheme.bodyMedium,
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(false),
                child: const Text('Cancel'),
              ),
              TextButton(
                onPressed: name.text.trim().isEmpty
                    ? null
                    : () => Navigator.of(ctx).pop(true),
                child: Text(isNew ? 'Add' : 'Save'),
              ),
            ],
          );
        },
      ),
    );

    if (saved != true) return;
    if (!mounted) return;
    final data = <String, Object?>{
      'category': name.text.trim(),
      'category_type': _type,
    };
    if (_type == 'EMPLOYEE') {
      data['super_percent'] = roundCents(superPercent);
      data['business_use'] = 100;
    } else {
      data['includes_gst'] = includesGst ? 'TRUE' : 'FALSE';
      data['business_use'] = businessUse.round();
    }

    final duplicate = widget.controller.findDuplicateCategory(
      name: (data['category'] ?? '').toString(),
      categoryType: _type,
      excludeRowId: isNew ? null : asInt(category!['_rowid']),
    );
    if (duplicate != null) {
      final dupName = (duplicate['category'] ?? name.text.trim()).toString();
      final noun = _type == 'EMPLOYEE' ? 'person' : 'category';
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          key: const Key('duplicate-category-dialog'),
          title: const Text('Possible duplicate category'),
          content: Text(
            "You've already got a $noun called \"$dupName\".\n\n"
            "Do you still want to ${isNew ? 'add' : 'save'} this duplicate?",
          ),
          actions: [
            TextButton(
              key: const Key('duplicate-category-cancel'),
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Cancel'),
            ),
            TextButton(
              key: const Key('duplicate-category-confirm'),
              onPressed: () => Navigator.of(ctx).pop(true),
              child: Text(isNew ? 'Add anyway' : 'Save anyway'),
            ),
          ],
        ),
      );
      if (confirmed != true) return;
      if (!mounted) return;
    }
    try {
      if (isNew) {
        widget.controller.addCategory(data);
      } else {
        final updated = widget.controller.updateCategory(
          asInt(category!['_rowid']),
          data,
        );
        if (updated > 0 && mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                'Renamed $updated row${updated == 1 ? '' : 's'} as well',
              ),
            ),
          );
        }
      }
      widget.controller.playSound(AppSound.success);
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.toString())));
      }
    }
  }
}

class _CategoryTile extends StatelessWidget {
  final Map<String, Object?> category;
  final AppController controller;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  const _CategoryTile({
    required this.category,
    required this.controller,
    required this.onEdit,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context) {
    final name = (category['category'] ?? '').toString();
    final type = (category['category_type'] ?? '').toString().toUpperCase();
    final isEmployee = type == 'EMPLOYEE';
    final gst = category['includes_gst']?.toString().toUpperCase() == 'TRUE';
    final use = asDouble(category['business_use'], 100);
    final superPercent = asDouble(category['super_percent'], 12);
    final detail = isEmployee
        ? 'Super ${superPercent > 1 ? superPercent.toStringAsFixed(1) : (superPercent * 100).toStringAsFixed(1)}%'
        : '${gst ? 'GST included' : 'GST-free'}  ·  ${use.toStringAsFixed(0)}% business use';
    return Padding(
      padding: const EdgeInsets.only(bottom: 7),
      child: Material(
        color: context.tint.sunken,
        borderRadius: BorderRadius.circular(13),
        clipBehavior: Clip.antiAlias,
        child: ListTile(
          dense: true,
          visualDensity: VisualDensity.compact,
          title: Text(
            name,
            style: context.text.bodyMedium!.copyWith(
              fontWeight: FontWeight.w600,
              fontSize: 13.5,
            ),
          ),
          subtitle: Text(
            detail,
            style: context.text.bodySmall!.copyWith(fontSize: 11),
          ),
          trailing: PopupMenuButton<String>(
            icon: const Icon(Icons.more_horiz, size: 20),
            onSelected: (value) {
              if (value == 'edit') onEdit();
              if (value == 'delete') onDelete();
            },
            itemBuilder: (context) => [
              const PopupMenuItem(value: 'edit', child: Text('Edit')),
              PopupMenuItem(
                value: 'delete',
                child: Text(
                  'Delete',
                  style: TextStyle(color: context.scheme.error),
                ),
              ),
            ],
          ),
          onTap: onEdit,
        ),
      ),
    );
  }
}
