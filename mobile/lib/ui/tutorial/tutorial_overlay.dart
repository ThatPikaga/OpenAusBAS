import 'package:material_ui/material_ui.dart';

import '../theme/app_theme.dart';

/// One stop on the first-launch guided tour.
class TutorialStep {
  /// Chapter grouping shown above the title and announced to screen readers.
  final String chapter;
  final String title;
  final String body;

  /// Tab to switch to while this step is shown, if any.
  final int? tabIndex;

  /// Widget to highlight with the coach-mark cutout, if any.
  final GlobalKey? targetKey;

  const TutorialStep({
    required this.chapter,
    required this.title,
    required this.body,
    this.tabIndex,
    this.targetKey,
  });
}

/// Accessible coach-mark overlay: a dimmed screen with one highlighted target
/// and a card explaining it, with Back / Skip / Next (or Done) controls.
///
/// The body scrolls inside a height-limited card so long explanations stay
/// readable on a phone without pushing the controls off screen.
class TutorialOverlay extends StatelessWidget {
  final TutorialStep step;
  final int stepNumber;
  final int totalSteps;
  final Rect? targetRect;
  final VoidCallback onNext;
  final VoidCallback onBack;
  final VoidCallback onSkip;

  const TutorialOverlay({
    super.key,
    required this.step,
    required this.stepNumber,
    required this.totalSteps,
    required this.targetRect,
    required this.onNext,
    required this.onBack,
    required this.onSkip,
  });

  bool get _isLast => stepNumber >= totalSteps;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final media = MediaQuery.of(context);
    final card = ConstrainedBox(
      constraints: BoxConstraints(
        maxWidth: 400,
        maxHeight: media.size.height * 0.78,
      ),
      child: Semantics(
        container: true,
        liveRegion: true,
        label:
            'OpenAusBAS tutorial. Chapter ${step.chapter}. '
            'Tutorial step $stepNumber of $totalSteps: ${step.title}. '
            '${step.body}',
        child: Material(
          color: scheme.surface,
          elevation: 10,
          borderRadius: BorderRadius.circular(20),
          clipBehavior: Clip.antiAlias,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 16, 20, 0),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            step.chapter.toUpperCase(),
                            key: const Key('tutorial-chapter'),
                            style: context.text.labelSmall!.copyWith(
                              color: scheme.primary,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 1.0,
                              fontSize: 10,
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          '$stepNumber / $totalSteps',
                          key: const Key('tutorial-progress'),
                          style: context.text.labelSmall!.copyWith(
                            color: scheme.onSurfaceVariant,
                            letterSpacing: 0.3,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      step.title,
                      style: context.text.titleMedium!.copyWith(
                        fontWeight: FontWeight.w800,
                        fontSize: 17,
                      ),
                    ),
                    const SizedBox(height: 9),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(3),
                      child: LinearProgressIndicator(
                        value: totalSteps == 0 ? 0 : stepNumber / totalSteps,
                        minHeight: 3,
                        backgroundColor: scheme.outlineVariant.withValues(
                          alpha: 0.55,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              Flexible(
                child: SingleChildScrollView(
                  key: const Key('tutorial-body-scroll'),
                  padding: const EdgeInsets.fromLTRB(20, 11, 20, 6),
                  child: Text(
                    step.body,
                    style: context.text.bodyMedium!.copyWith(
                      fontSize: 13.5,
                      height: 1.45,
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(14, 6, 14, 12),
                child: Row(
                  children: [
                    TextButton(
                      key: const Key('tutorial-skip'),
                      onPressed: onSkip,
                      child: const Text('Skip'),
                    ),
                    const Spacer(),
                    if (stepNumber > 1)
                      TextButton(
                        key: const Key('tutorial-back'),
                        onPressed: onBack,
                        child: const Text('Back'),
                      ),
                    const SizedBox(width: 4),
                    FilledButton(
                      key: const Key('tutorial-next'),
                      onPressed: onNext,
                      child: Text(_isLast ? 'Done' : 'Next'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );

    Widget positionedCard() {
      if (targetRect == null) {
        return Center(
          child: Padding(padding: const EdgeInsets.all(20), child: card),
        );
      }
      final target = targetRect!;
      const gap = 14.0;
      final spaceAbove = target.top - media.padding.top;
      final spaceBelow =
          media.size.height - media.padding.bottom - target.bottom;
      if (spaceAbove >= spaceBelow || spaceBelow < 220) {
        final bottom = (media.size.height - target.top + gap)
            .clamp(16.0, media.size.height)
            .toDouble();
        return Positioned(
          left: 16,
          right: 16,
          bottom: bottom,
          child: Align(alignment: Alignment.bottomCenter, child: card),
        );
      }
      return Positioned(
        left: 16,
        right: 16,
        top: target.bottom + gap,
        child: Align(alignment: Alignment.topCenter, child: card),
      );
    }

    return Semantics(
      scopesRoute: true,
      namesRoute: true,
      explicitChildNodes: true,
      label: 'OpenAusBAS tutorial',
      child: Stack(
        children: [
          const Positioned.fill(
            child: ModalBarrier(dismissible: false, color: Colors.transparent),
          ),
          Positioned.fill(
            child: IgnorePointer(
              child: CustomPaint(
                painter: _TutorialScrimPainter(
                  targetRect: targetRect,
                  scrimColor: Colors.black.withValues(alpha: 0.56),
                  highlightColor: scheme.primary,
                ),
              ),
            ),
          ),
          positionedCard(),
        ],
      ),
    );
  }
}

class _TutorialScrimPainter extends CustomPainter {
  final Rect? targetRect;
  final Color scrimColor;
  final Color highlightColor;

  const _TutorialScrimPainter({
    required this.targetRect,
    required this.scrimColor,
    required this.highlightColor,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final screen = Path()..addRect(Offset.zero & size);
    final target = targetRect;
    if (target == null) {
      canvas.drawPath(screen, Paint()..color = scrimColor);
      return;
    }
    final holeRect = target.inflate(6);
    final hole = Path()
      ..addRRect(RRect.fromRectAndRadius(holeRect, const Radius.circular(14)));
    final scrim = Path.combine(PathOperation.difference, screen, hole);
    canvas.drawPath(scrim, Paint()..color = scrimColor);
    canvas.drawRRect(
      RRect.fromRectAndRadius(holeRect, const Radius.circular(14)),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..color = highlightColor,
    );
  }

  @override
  bool shouldRepaint(covariant _TutorialScrimPainter oldDelegate) {
    return oldDelegate.targetRect != targetRect ||
        oldDelegate.scrimColor != scrimColor ||
        oldDelegate.highlightColor != highlightColor;
  }
}
