import 'package:material_ui/material_ui.dart';

import '../../core/abn.dart';
import '../../core/rules.dart';
import '../../data/app_controller.dart';
import '../../data/qbs_database.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';

class WorksheetSetupPage extends StatefulWidget {
  final AppController controller;
  final bool firstRun;
  final Worksheet? template;

  const WorksheetSetupPage({
    super.key,
    required this.controller,
    this.firstRun = false,
    this.template,
  });

  @override
  State<WorksheetSetupPage> createState() => _WorksheetSetupPageState();
}

class _WorksheetSetupPageState extends State<WorksheetSetupPage> {
  late final TextEditingController _business;
  late final TextEditingController _abn;
  late final TextEditingController _gst;
  late int _taxYear;
  bool _copyCategories = true;
  bool _submitting = false;
  String? _error;
  final _formKey = GlobalKey<FormState>();

  @override
  void initState() {
    super.initState();
    final t = widget.template;
    _business = TextEditingController(text: t?.businessName ?? '');
    _abn = TextEditingController(text: t?.abn ?? '');
    _gst = TextEditingController(text: (t?.gst ?? 10).toStringAsFixed(0));
    _taxYear = (t?.taxYear ?? widget.controller.currentTaxYear) +
        (t == null ? 0 : 1);
    if (_taxYear > widget.controller.currentTaxYear + 1) {
      _taxYear = widget.controller.currentTaxYear + 1;
    }
  }

  @override
  void dispose() {
    _business.dispose();
    _abn.dispose();
    _gst.dispose();
    super.dispose();
  }

  List<int> get _years {
    final now = widget.controller.currentTaxYear;
    return [for (var y = now + 1; y >= now - 10; y--) y];
  }

  @override
  Widget build(BuildContext context) {
    final tint = context.tint;
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.firstRun ? 'New BAS file' : 'New worksheet'),
        leading: IconButton(
          icon: const Icon(Icons.close),
          onPressed: () => Navigator.of(context).maybePop(),
        ),
      ),
      body: SafeArea(
        top: false,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 560),
            child: Form(
              key: _formKey,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
                children: [
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: tint.bas,
                      borderRadius: BorderRadius.circular(16),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Icon(Icons.info_outline,
                            size: 19, color: context.scheme.primary),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            'One worksheet per business per financial year. This '
                            'creates the tables inside your .qbs file using the same '
                            'layout as other BAS software.',
                            style: context.text.bodySmall!.copyWith(fontSize: 12.5),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 20),
                  FieldGroup(
                    label: 'Business name',
                    child: TextFormField(
                      controller: _business,
                      textCapitalization: TextCapitalization.words,
                      textInputAction: TextInputAction.next,
                      decoration: const InputDecoration(
                        hintText: 'e.g. Kangaroo Coast Coffee Roasters',
                      ),
                      validator: (value) =>
                          (value ?? '').trim().isEmpty ? 'Enter the business name' : null,
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                  FieldGroup(
                    label: 'ABN',
                    hint: 'Optional. 11 digits; the checksum is checked as you type.',
                    child: TextFormField(
                      controller: _abn,
                      keyboardType: TextInputType.number,
                      textInputAction: TextInputAction.next,
                      decoration: InputDecoration(
                        hintText: 'e.g. 51 824 753 556',
                        suffixIcon: _abn.text.trim().isEmpty
                            ? null
                            : Padding(
                                padding: const EdgeInsets.only(right: 12),
                                child: Icon(
                                  validAbn(_abn.text)
                                      ? Icons.check_circle_outline
                                      : Icons.error_outline,
                                  size: 20,
                                  color: validAbn(_abn.text)
                                      ? tint.ok
                                      : context.scheme.onSurfaceVariant,
                                ),
                              ),
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                  FieldGroup(
                    label: 'Financial year',
                    hint: 'The year that ends on 30 June. GST quarters follow it.',
                    child: DropdownButtonFormField<int>(
                      initialValue: _taxYear,
                      isExpanded: true,
                      decoration: const InputDecoration(),
                      items: [
                        for (final year in _years)
                          DropdownMenuItem(
                            value: year,
                            child: Text('FY ${fyLabel(year)}   ·   ends 30 Jun $year'),
                          ),
                      ],
                      onChanged: (value) {
                        if (value != null) setState(() => _taxYear = value);
                      },
                    ),
                  ),
                  FieldGroup(
                    label: 'GST rate',
                    hint: '10% is the current ATO rate. Older files can hold other rates.',
                    child: TextFormField(
                      controller: _gst,
                      keyboardType:
                          const TextInputType.numberWithOptions(decimal: true),
                      decoration: const InputDecoration(
                        suffixText: '%',
                        hintText: '10',
                      ),
                      validator: (value) {
                        final rate = double.tryParse((value ?? '').trim());
                        if (rate == null || rate <= 0 || rate > 50) {
                          return 'Enter a GST rate between 0 and 50';
                        }
                        return null;
                      },
                    ),
                  ),
                  if (widget.controller.worksheets.isNotEmpty)
                    Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      decoration: BoxDecoration(
                        color: context.tint.sunken,
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: SwitchListTile.adaptive(
                        value: _copyCategories,
                        onChanged: (value) =>
                            setState(() => _copyCategories = value),
                        title: Text('Copy categories from the latest worksheet',
                            style: context.text.bodyMedium),
                        subtitle: Text(
                          'Keeps your category names, GST flags and business-use defaults.',
                          style: context.text.bodySmall!.copyWith(fontSize: 12),
                        ),
                        activeTrackColor: context.scheme.primary,
                      ),
                    ),
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Text(
                        _error!,
                        style: context.text.bodySmall!
                            .copyWith(color: context.tint.bad, fontSize: 12.5),
                      ),
                    ),
                  const SizedBox(height: 8),
                  FilledButton.icon(
                    onPressed: _submitting ? null : _submit,
                    icon: _submitting
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.receipt_long_outlined, size: 20),
                    label: Text(widget.firstRun
                        ? 'Create my BAS file'
                        : 'Create worksheet'),
                  ),
                  const SizedBox(height: 10),
                  TextButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    child: const Text('Cancel'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? true)) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _submitting = true;
      _error = null;
    });
    final business = _business.text.trim();
    final abn = _abn.text.trim();
    final gst = double.parse(_gst.text.trim());
    try {
      if (widget.firstRun) {
        await widget.controller.createFirstWorksheet(
          businessName: business,
          abn: abn,
          taxYear: _taxYear,
          gst: gst,
          copyCategories: _copyCategories,
        );
      } else {
        await Future<void>.delayed(const Duration(milliseconds: 120));
        widget.controller.createWorksheet(
          businessName: business,
          abn: abn,
          taxYear: _taxYear,
          gst: gst,
          copyCategories: _copyCategories,
        );
      }
      if (!mounted) return;
      Navigator.of(context).maybePop();
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _error = error.toString().replaceFirst('ArgumentError: ', '');
      });
    }
  }
}
