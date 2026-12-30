import 'package:material_ui/material_ui.dart';
import 'package:intl/intl.dart';

import '../../core/money.dart';
import '../theme/app_theme.dart';

/// A flat, bordered card. Most of the app is built out of these.
class SectionCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? color;
  final Color? borderColor;
  final VoidCallback? onTap;
  final double radius;

  const SectionCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.color,
    this.borderColor,
    this.onTap,
    this.radius = 20,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(radius),
      side: BorderSide(
        color: borderColor ??
            context.tint.basHead.withValues(alpha: context.isDark ? 1 : 0.55),
      ),
    );
    // The background is painted by Material (not a Container decoration) so
    // ListTiles inside the card keep working ink splashes.
    final body = Container(
      width: double.infinity,
      padding: padding,
      child: child,
    );
    return Material(
      color: color ?? scheme.surface,
      shape: shape,
      clipBehavior: Clip.antiAlias,
      child: onTap == null
          ? body
          : InkWell(onTap: onTap, child: body),
    );
  }
}

class SectionHeading extends StatelessWidget {
  final String title;
  final String? caption;
  final Widget? trailing;
  final EdgeInsetsGeometry padding;

  const SectionHeading(
    this.title, {
    super.key,
    this.caption,
    this.trailing,
    this.padding = const EdgeInsets.fromLTRB(4, 22, 4, 10),
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: padding,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title.toUpperCase(),
                  style: context.text.labelSmall!.copyWith(
                    color: context.scheme.primary,
                    letterSpacing: 1.4,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                if (caption != null) ...[
                  const SizedBox(height: 3),
                  Text(caption!, style: context.text.bodySmall),
                ],
              ],
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }
}

class IconBadge extends StatelessWidget {
  final IconData icon;
  final Color background;
  final Color foreground;
  final double size;

  const IconBadge({
    super.key,
    required this.icon,
    required this.background,
    required this.foreground,
    this.size = 38,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(size * 0.3),
      ),
      alignment: Alignment.center,
      child: Icon(icon, size: size * 0.52, color: foreground),
    );
  }
}

/// Tabular figures keep columns of money aligned.
TextStyle moneyStyle(
  BuildContext context, {
  double size = 14,
  FontWeight weight = FontWeight.w700,
  Color? color,
}) {
  return context.text.bodyMedium!.copyWith(
    fontSize: size,
    fontWeight: weight,
    color: color,
    fontFeatures: const [FontFeature.tabularFigures()],
    letterSpacing: -0.2,
  );
}

class MoneyText extends StatelessWidget {
  final double value;
  final double size;
  final FontWeight weight;
  final Color? color;
  final bool zeroDash;

  const MoneyText(
    this.value, {
    super.key,
    this.size = 14,
    this.weight = FontWeight.w700,
    this.color,
    this.zeroDash = false,
  });

  @override
  Widget build(BuildContext context) {
    return Text(
      money(value, zeroDash: zeroDash),
      style: moneyStyle(context, size: size, weight: weight, color: color),
    );
  }
}

class BasRow extends StatelessWidget {
  final String label;
  final String code;
  final double value;
  final bool emphasis;
  final bool last;
  final bool negativeIsGood;
  final VoidCallback? onTap;

  const BasRow({
    super.key,
    required this.label,
    required this.code,
    required this.value,
    this.emphasis = false,
    this.last = false,
    this.negativeIsGood = false,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final valueColor = emphasis
        ? scheme.primary
        : (negativeIsGood && value < 0 ? context.tint.ok : scheme.onSurface);
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 2),
        child: Row(
          children: [
            Expanded(
              child: Row(
                children: [
                  Flexible(
                    child: Text(
                      label,
                      style: context.text.bodyMedium!.copyWith(
                        color: scheme.onSurface,
                        fontWeight:
                            emphasis ? FontWeight.w700 : FontWeight.w500,
                      ),
                    ),
                  ),
                  const SizedBox(width: 7),
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 5, vertical: 1.5),
                    decoration: BoxDecoration(
                      color: context.tint.sunken,
                      borderRadius: BorderRadius.circular(5),
                    ),
                    child: Text(
                      code,
                      style: context.text.labelSmall!.copyWith(
                        fontSize: 9.5,
                        letterSpacing: 0.4,
                        color: context.scheme.onSurfaceVariant,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Text(
              money(value),
              style: moneyStyle(
                context,
                size: emphasis ? 15.5 : 14,
                weight: emphasis ? FontWeight.w800 : FontWeight.w600,
                color: valueColor,
              ),
            ),
            if (onTap != null) ...[
              const SizedBox(width: 4),
              Icon(Icons.edit_outlined,
                  size: 14, color: scheme.onSurfaceVariant),
            ],
          ],
        ),
      ),
    );
  }
}

class DividerLine extends StatelessWidget {
  const DividerLine({super.key});

  @override
  Widget build(BuildContext context) {
    return Divider(height: 1, color: context.tint.basHead.withValues(alpha: 0.5));
  }
}

class WarningBanner extends StatelessWidget {
  final String title;
  final String? message;
  final IconData icon;
  final VoidCallback? onTap;

  const WarningBanner({
    super.key,
    required this.title,
    this.message,
    this.icon = Icons.error_outline,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final fg = context.tint.warningFg;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Container(
          padding: const EdgeInsets.all(13),
          decoration: BoxDecoration(
            color: context.tint.warningBg,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: fg.withValues(alpha: 0.2)),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 19, color: fg),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: context.text.bodyMedium!.copyWith(
                        color: fg,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (message != null) ...[
                      const SizedBox(height: 2),
                      Text(
                        message!,
                        style: context.text.bodySmall!.copyWith(
                          color: fg.withValues(alpha: 0.82),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              if (onTap != null)
                Icon(Icons.chevron_right, size: 20, color: fg),
            ],
          ),
        ),
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  final IconData icon;
  final String title;
  final String message;
  final Widget? action;

  const EmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
    this.action,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 36),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 40, color: context.scheme.primary.withValues(alpha: 0.8)),
          const SizedBox(height: 14),
          Text(title,
              textAlign: TextAlign.center,
              style: context.text.titleMedium!.copyWith(fontSize: 16)),
          const SizedBox(height: 6),
          Text(message,
              textAlign: TextAlign.center,
              style: context.text.bodySmall!.copyWith(fontSize: 13)),
          if (action != null) ...[const SizedBox(height: 18), action!],
        ],
      ),
    );
  }
}

Future<T?> showBasSheet<T>(
  BuildContext context, {
  required WidgetBuilder builder,
  bool isDismissible = true,
  bool enableDrag = true,
}) {
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    isDismissible: isDismissible,
    enableDrag: enableDrag,
    constraints: const BoxConstraints(maxWidth: 640),
    builder: (ctx) {
      return Padding(
        padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
        child: builder(ctx),
      );
    },
  );
}

class SheetHeader extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget? trailing;
  final EdgeInsetsGeometry padding;

  const SheetHeader(
    this.title, {
    super.key,
    this.subtitle,
    this.trailing,
    this.padding = const EdgeInsets.fromLTRB(20, 2, 14, 14),
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: padding,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: context.text.headlineSmall),
                if (subtitle != null) ...[
                  const SizedBox(height: 4),
                  Text(subtitle!, style: context.text.bodySmall),
                ],
              ],
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }
}

/// Lets a sheet scroll with the keyboard and keep its action row reachable.
class SheetBody extends StatelessWidget {
  final List<Widget> children;
  final EdgeInsetsGeometry padding;

  const SheetBody({
    super.key,
    required this.children,
    this.padding = const EdgeInsets.fromLTRB(20, 0, 20, 24),
  });

  @override
  Widget build(BuildContext context) {
    final height = MediaQuery.sizeOf(context).height;
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: height * 0.9),
      child: SingleChildScrollView(
        padding: padding,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: children,
        ),
      ),
    );
  }
}

class FieldGroup extends StatelessWidget {
  final String label;
  final Widget child;
  final String? hint;

  const FieldGroup({
    super.key,
    required this.label,
    required this.child,
    this.hint,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(left: 2, bottom: 6),
            child: Text(
              label,
              style: context.text.labelMedium!.copyWith(
                fontWeight: FontWeight.w700,
                color: context.scheme.onSurface,
                fontSize: 12.5,
              ),
            ),
          ),
          child,
          if (hint != null)
            Padding(
              padding: const EdgeInsets.only(left: 2, top: 5),
              child: Text(hint!, style: context.text.bodySmall!.copyWith(fontSize: 11.5)),
            ),
        ],
      ),
    );
  }
}

class StatPair extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;
  final CrossAxisAlignment alignment;

  const StatPair({
    super.key,
    required this.label,
    required this.value,
    this.valueColor,
    this.alignment = CrossAxisAlignment.start,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: alignment,
      children: [
        Text(
          label,
          style: context.text.labelSmall!.copyWith(
            fontSize: 10,
            letterSpacing: 0.7,
            color: context.scheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          value,
          style: moneyStyle(
            context,
            size: 14.5,
            weight: FontWeight.w800,
            color: valueColor,
          ),
        ),
      ],
    );
  }
}

String longDate(String iso) {
  final date = DateTime.tryParse(iso);
  if (date == null) return iso;
  return DateFormat('d MMM yyyy').format(date);
}

String shortDate(String iso) {
  final date = DateTime.tryParse(iso);
  if (date == null) return iso;
  return DateFormat('d MMM').format(date);
}

String monthYear(String iso) {
  final date = DateTime.tryParse(iso);
  if (date == null) return iso;
  return DateFormat('MMMM yyyy').format(date);
}

String periodRange(int quarter, int fyEnd) {
  final startYear = fyEnd - 1;
  return switch (quarter) {
    1 => '1 Jul – 30 Sep $startYear',
    2 => '1 Oct – 31 Dec $startYear',
    3 => '1 Jan – 31 Mar $fyEnd',
    _ => '1 Apr – 30 Jun $fyEnd',
  };
}

Future<bool> showConfirmDialog(
  BuildContext context, {
  required String title,
  required String message,
  String confirmLabel = 'Delete',
  bool destructive = true,
}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(false),
          child: const Text('Cancel'),
        ),
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(true),
          style: destructive
              ? TextButton.styleFrom(
                  foregroundColor: Theme.of(ctx).colorScheme.error)
              : null,
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return result ?? false;
}
