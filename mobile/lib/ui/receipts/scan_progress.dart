/// "Reading the receipt" — the small panel shown while a photo is being
/// OCR'd, parsed and categorised, before [ReceiptReviewSheet] opens.
///
/// It is deliberately dumb: the caller owns the pipeline and just moves the
/// [stage] along. Drop it inside a bottom sheet, a dialog or the scan screen:
///
/// ```dart
/// showBasSheet<void>(
///   context,
///   builder: (_) => const ScanProgressPanel(stage: ScanStage.readingText),
/// );
/// ```
library;

import 'package:material_ui/material_ui.dart';

import '../theme/app_theme.dart';
import '../widgets/common.dart';

/// Where the receipt pipeline is up to.
enum ScanStage {
  /// Decoding the capture and checking it is a receipt at all.
  readingPhoto,

  /// Running text recognition on the photo.
  readingText,

  /// Pulling the merchant, date, total and GST out of the text.
  findingNumbers,

  /// Matching the merchant against the category library.
  checkingNumbers,

  /// Finished — the review screen is about to open.
  done,
}

/// A quiet, theme-following progress panel for the receipt pipeline.
///
/// Shows a spinner (or a tick when [stage] is [ScanStage.done]), a headline,
/// a one-line explanation and a thin progress bar. Everything is styled from
/// the app theme via [SectionCard] so it matches the rest of OpenAusBAS.
class ScanProgressPanel extends StatelessWidget {
  final ScanStage stage;

  /// Overrides the headline for the stage.
  final String? title;

  /// Overrides the explanation for the stage.
  final String? message;

  /// File name of the capture, shown under the message when present.
  final String? fileName;

  /// Completed fraction 0..1, when the caller can estimate it. Otherwise the
  /// bar is indeterminate.
  final double? progress;

  /// Hides the explanation line, for very tight spaces.
  final bool compact;

  final EdgeInsetsGeometry padding;

  const ScanProgressPanel({
    super.key,
    this.stage = ScanStage.readingPhoto,
    this.title,
    this.message,
    this.fileName,
    this.progress,
    this.compact = false,
    this.padding = const EdgeInsets.all(16),
  });

  bool get _isDone => stage == ScanStage.done;

  String get _defaultTitle => switch (stage) {
        ScanStage.readingPhoto => 'Reading the photo…',
        ScanStage.readingText => 'Reading the words…',
        ScanStage.findingNumbers => 'Finding the numbers…',
        ScanStage.checkingNumbers => 'Working out the category…',
        ScanStage.done => 'Got the receipt',
      };

  String get _defaultMessage => switch (stage) {
        ScanStage.readingPhoto =>
          'Making sure the whole receipt is in the frame.',
        ScanStage.readingText =>
          'A long receipt can take a few seconds. Nothing leaves your phone.',
        ScanStage.findingNumbers =>
          'Checking the merchant, the date, the total and the GST.',
        ScanStage.checkingNumbers =>
          'Matching the merchant against your categories.',
        ScanStage.done => 'Have a look before we save it.',
      };

  IconData get _icon => switch (stage) {
        ScanStage.readingPhoto => Icons.image_outlined,
        ScanStage.readingText => Icons.text_fields_outlined,
        ScanStage.findingNumbers => Icons.calculate_outlined,
        ScanStage.checkingNumbers => Icons.sell_outlined,
        ScanStage.done => Icons.check_circle_outline,
      };

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final accent = _isDone ? context.tint.ok : scheme.primary;
    final headline = title ?? _defaultTitle;
    final explanation = message ?? _defaultMessage;

    return SectionCard(
      padding: padding,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _StageMark(icon: _icon, done: _isDone, color: accent),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Semantics(
                      liveRegion: true,
                      label: 'Receipt scan: $headline',
                      child: Text(
                        headline,
                        style: context.text.titleSmall!.copyWith(
                          fontWeight: FontWeight.w700,
                          color: scheme.onSurface,
                        ),
                      ),
                    ),
                    if (!compact) ...[
                      const SizedBox(height: 3),
                      Text(
                        explanation,
                        style: context.text.bodySmall!
                            .copyWith(fontSize: 12.5),
                      ),
                    ],
                    if (fileName != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(
                          fileName!,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: context.text.bodySmall!.copyWith(
                            fontSize: 11,
                            color: scheme.onSurfaceVariant,
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              minHeight: 4,
              value: _isDone ? 1 : progress,
              backgroundColor: context.tint.sunken,
              valueColor: AlwaysStoppedAnimation<Color>(accent),
              semanticsLabel: 'Scan progress',
            ),
          ),
        ],
      ),
    );
  }
}

class _StageMark extends StatelessWidget {
  final IconData icon;
  final bool done;
  final Color color;

  const _StageMark({
    required this.icon,
    required this.done,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 38,
      height: 38,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Icon(icon, size: 20, color: color),
          if (!done)
            SizedBox(
              width: 38,
              height: 38,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                valueColor: AlwaysStoppedAnimation<Color>(
                  color.withValues(alpha: 0.45),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
