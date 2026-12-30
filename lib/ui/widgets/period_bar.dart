import 'package:material_ui/material_ui.dart';

import '../theme/app_theme.dart';

/// The BAS period chips: Annual, Q1–Q4 and Monthly. Monthly does not change
/// the period; it opens the monthly summary.
class PeriodBar extends StatelessWidget {
  final int selected; // 0 = annual, 1–4 = quarter
  final ValueChanged<int> onChanged;
  final VoidCallback onMonthly;

  const PeriodBar({
    super.key,
    required this.selected,
    required this.onChanged,
    required this.onMonthly,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        for (final (value, label) in const [
          (0, 'Annual'),
          (1, 'Q1'),
          (2, 'Q2'),
          (3, 'Q3'),
          (4, 'Q4'),
        ])
          Expanded(
            child: _PeriodChip(
              label: label,
              selected: selected == value,
              onTap: () => onChanged(value),
            ),
          ),
        Expanded(
          child: _PeriodChip(
            label: 'Monthly',
            selected: false,
            onTap: onMonthly,
          ),
        ),
      ],
    );
  }
}

class _PeriodChip extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _PeriodChip({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final ink = selected ? scheme.onPrimary : scheme.onSurface;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 2),
      child: Material(
        color: selected ? scheme.primary : scheme.surface,
        borderRadius: BorderRadius.circular(13),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(13),
          child: Container(
            height: 36,
            alignment: Alignment.center,
            padding: const EdgeInsets.symmetric(horizontal: 4),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(13),
              border: Border.all(
                color: selected
                    ? scheme.primary
                    : context.tint.basHead.withValues(alpha: 0.7),
              ),
            ),
            child: FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                label,
                maxLines: 1,
                style: context.text.labelLarge!.copyWith(
                  color: ink,
                  fontWeight: FontWeight.w800,
                  fontSize: 12.5,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
