import 'dart:math' as math;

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

  /// When true the user must tap the highlighted real control to advance.
  final bool requiresTap;

  /// Short instruction shown for a tap-required step, e.g. "Tap the BAS tab".
  final String? actionLabel;

  const TutorialStep({
    required this.chapter,
    required this.title,
    required this.body,
    this.tabIndex,
    this.targetKey,
    this.requiresTap = false,
    this.actionLabel,
  });
}

/// Non-blocking accessible coach-mark overlay: a dimmed cutout around the
/// real target, an animated fake-tap indicator and a card explaining it.
///
/// The scrim ignores pointers so the real app underneath stays usable — taps
/// on nav destinations, chips and buttons reach the live widgets. The card
/// itself stays hit-testable and is placed above or below the target so it
/// never covers the control being explained.
class TutorialOverlay extends StatefulWidget {
  final TutorialStep step;
  final int stepNumber;
  final int totalSteps;
  final Rect? targetRect;
  final VoidCallback onNext;
  final VoidCallback onBack;
  final VoidCallback onSkip;

  /// Incremented by the shell when the user taps somewhere other than the
  /// highlighted target, to trigger a gentle hint pulse.
  final int hintTick;

  /// Key for the tutorial card so the shell can recognise card taps and
  /// ignore them when checking for target taps.
  final GlobalKey? cardKey;

  const TutorialOverlay({
    super.key,
    required this.step,
    required this.stepNumber,
    required this.totalSteps,
    required this.targetRect,
    required this.onNext,
    required this.onBack,
    required this.onSkip,
    this.hintTick = 0,
    this.cardKey,
  });

  @override
  State<TutorialOverlay> createState() => _TutorialOverlayState();
}

class _TutorialOverlayState extends State<TutorialOverlay>
    with SingleTickerProviderStateMixin {
  static const _cycle = Duration(milliseconds: 1500);
  static const _maxCycles = 2;

  late final AnimationController _controller;
  int _cycles = 0;
  bool _reduceMotion = false;
  bool _showWrongTapNotice = false;
  bool _initialised = false;

  bool get _isLast => widget.stepNumber >= widget.totalSteps;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(vsync: this, duration: _cycle)
      ..addStatusListener(_onStatus);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final reduce = MediaQuery.disableAnimationsOf(context);
    if (!_initialised || reduce != _reduceMotion) {
      _reduceMotion = reduce;
      _initialised = true;
      _restartAnimation();
    }
  }

  @override
  void didUpdateWidget(covariant TutorialOverlay oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.stepNumber != widget.stepNumber) {
      _showWrongTapNotice = false;
      _restartAnimation();
    } else if (oldWidget.hintTick != widget.hintTick) {
      _showWrongTapNotice = true;
      _restartAnimation();
    } else if (oldWidget.targetRect == null && widget.targetRect != null) {
      _restartAnimation();
    }
  }

  @override
  void dispose() {
    _controller.removeStatusListener(_onStatus);
    _controller.dispose();
    super.dispose();
  }

  void _onStatus(AnimationStatus status) {
    if (status != AnimationStatus.completed) return;
    if (!mounted || _reduceMotion || widget.targetRect == null) return;
    if (_cycles < _maxCycles - 1) {
      _cycles++;
      _controller.forward(from: 0);
    }
  }

  void _restartAnimation() {
    if (_reduceMotion || widget.targetRect == null) {
      _controller.stop();
      _controller.value = 0.58;
      return;
    }
    _cycles = 0;
    _controller.forward(from: 0);
  }

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    final media = MediaQuery.of(context);
    final target = widget.targetRect;
    final required = widget.step.requiresTap;

    return LayoutBuilder(
      builder: (context, constraints) {
        final size = constraints.biggest;

        Widget card(double maxHeight) {
          final hintText = _showWrongTapNotice
              ? 'Not quite — ${widget.step.actionLabel ?? 'tap the highlighted control'}.'
              : (widget.step.actionLabel ??
                    'Tap the highlighted control to continue.');
          return KeyedSubtree(
            key: const Key('tutorial-card'),
            child: ConstrainedBox(
              constraints: BoxConstraints(maxWidth: 400, maxHeight: maxHeight),
              child: Semantics(
                container: true,
                liveRegion: true,
                label:
                    'OpenAusBAS tutorial. Chapter ${widget.step.chapter}. '
                    'Tutorial step ${widget.stepNumber} of ${widget.totalSteps}: '
                    '${widget.step.title}. ${widget.step.body}'
                    '${required ? ' ${widget.step.actionLabel ?? 'Tap the highlighted control to continue.'}' : ''}',
                child: Material(
                  key: widget.cardKey,
                  color: scheme.surface,
                  elevation: 10,
                  borderRadius: BorderRadius.circular(20),
                  clipBehavior: Clip.antiAlias,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Padding(
                        padding: const EdgeInsets.fromLTRB(16, 4, 8, 0),
                        child: Row(
                          children: [
                            Expanded(
                              child: Text(
                                widget.step.chapter.toUpperCase(),
                                key: const Key('tutorial-chapter'),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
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
                              '${widget.stepNumber} / ${widget.totalSteps}',
                              key: const Key('tutorial-progress'),
                              style: context.text.labelSmall!.copyWith(
                                color: scheme.onSurfaceVariant,
                                letterSpacing: 0.3,
                              ),
                            ),
                            IconButton(
                              key: const Key('tutorial-close'),
                              tooltip: 'Close tutorial',
                              visualDensity: VisualDensity.compact,
                              constraints: const BoxConstraints(
                                minWidth: 30,
                                minHeight: 30,
                              ),
                              padding: EdgeInsets.zero,
                              iconSize: 18,
                              onPressed: widget.onSkip,
                              icon: const Icon(Icons.close),
                            ),
                          ],
                        ),
                      ),
                      Flexible(
                        child: SingleChildScrollView(
                          key: const Key('tutorial-body-scroll'),
                          padding: const EdgeInsets.fromLTRB(20, 4, 20, 6),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                widget.step.title,
                                style: context.text.titleMedium!.copyWith(
                                  fontWeight: FontWeight.w800,
                                  fontSize: 17,
                                ),
                              ),
                              const SizedBox(height: 8),
                              ClipRRect(
                                borderRadius: BorderRadius.circular(3),
                                child: LinearProgressIndicator(
                                  value: widget.totalSteps == 0
                                      ? 0
                                      : widget.stepNumber / widget.totalSteps,
                                  minHeight: 3,
                                  backgroundColor: scheme.outlineVariant
                                      .withValues(alpha: 0.55),
                                ),
                              ),
                              const SizedBox(height: 9),
                              Text(
                                widget.step.body,
                                style: context.text.bodyMedium!.copyWith(
                                  fontSize: 13.5,
                                  height: 1.45,
                                  color: scheme.onSurfaceVariant,
                                ),
                              ),
                              if (required) ...[
                                const SizedBox(height: 10),
                                Container(
                                  key: Key(
                                    _showWrongTapNotice
                                        ? 'tutorial-wrong-tap-hint'
                                        : 'tutorial-tap-hint',
                                  ),
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 8,
                                  ),
                                  decoration: BoxDecoration(
                                    color:
                                        (_showWrongTapNotice
                                                ? scheme.error
                                                : scheme.primary)
                                            .withValues(alpha: 0.10),
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: Row(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Icon(
                                        _showWrongTapNotice
                                            ? Icons.touch_app_outlined
                                            : Icons.touch_app,
                                        size: 17,
                                        color: _showWrongTapNotice
                                            ? scheme.error
                                            : scheme.primary,
                                      ),
                                      const SizedBox(width: 7),
                                      Expanded(
                                        child: Text(
                                          hintText,
                                          style: context.text.bodySmall!
                                              .copyWith(
                                                fontSize: 11.8,
                                                height: 1.3,
                                                fontWeight: FontWeight.w600,
                                                color: _showWrongTapNotice
                                                    ? scheme.error
                                                    : scheme.primary,
                                              ),
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.fromLTRB(12, 0, 12, 6),
                        child: Row(
                          children: [
                            TextButton(
                              key: const Key('tutorial-skip'),
                              onPressed: widget.onSkip,
                              child: const Text('Skip'),
                            ),
                            const Spacer(),
                            if (widget.stepNumber > 1)
                              TextButton(
                                key: const Key('tutorial-back'),
                                onPressed: widget.onBack,
                                child: const Text('Back'),
                              ),
                            const SizedBox(width: 4),
                            FilledButton(
                              key: const Key('tutorial-next'),
                              onPressed: required ? null : widget.onNext,
                              child: Text(
                                required
                                    ? 'Tap above'
                                    : (_isLast ? 'Done' : 'Next'),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          );
        }

        Widget positionedCard() {
          if (target == null) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: card(math.min(media.size.height * 0.78, 560)),
              ),
            );
          }
          const gap = 14.0;
          final topLimit = media.padding.top + 8;
          final bottomLimit = size.height - media.padding.bottom - 8;
          final spaceAbove = (target.top - gap - topLimit).clamp(
            0.0,
            double.infinity,
          );
          final spaceBelow = (bottomLimit - target.bottom - gap).clamp(
            0.0,
            double.infinity,
          );
          final placeAbove = spaceAbove >= spaceBelow;
          final available = placeAbove ? spaceAbove : spaceBelow;
          if (available < 102) {
            // On very short screens a large target can leave no room beside
            // it; keep the card on screen and usable rather than overflowing.
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: card(math.min(size.height * 0.78, 240)),
              ),
            );
          }
          final maxHeight = math.min(size.height * 0.78, available);
          if (placeAbove) {
            final bottom = size.height - target.top + gap;
            return Positioned(
              left: 16,
              right: 16,
              bottom: bottom,
              child: Align(
                alignment: Alignment.bottomCenter,
                child: card(maxHeight),
              ),
            );
          }
          return Positioned(
            left: 16,
            right: 16,
            top: target.bottom + gap,
            child: Align(
              alignment: Alignment.topCenter,
              child: card(maxHeight),
            ),
          );
        }

        return Semantics(
          scopesRoute: true,
          namesRoute: true,
          explicitChildNodes: true,
          label: 'OpenAusBAS tutorial',
          child: Stack(
            children: [
              Positioned.fill(
                child: IgnorePointer(
                  child: AnimatedBuilder(
                    animation: _controller,
                    builder: (context, _) => CustomPaint(
                      key: const Key('tutorial-highlight'),
                      painter: _TutorialScrimPainter(
                        targetRect: target,
                        scrimColor: Colors.black.withValues(alpha: 0.56),
                        highlightColor: _showWrongTapNotice
                            ? scheme.error
                            : scheme.primary,
                        pulse: _controller.value,
                      ),
                    ),
                  ),
                ),
              ),
              if (target != null)
                Positioned.fill(
                  child: IgnorePointer(
                    child: _TapIndicator(
                      key: const Key('tutorial-tap-indicator'),
                      controller: _controller,
                      target: target,
                      size: size,
                      color: scheme.primary,
                    ),
                  ),
                ),
              positionedCard(),
            ],
          ),
        );
      },
    );
  }
}

class _TapIndicator extends StatelessWidget {
  final AnimationController controller;
  final Rect target;
  final Size size;
  final Color color;

  const _TapIndicator({
    super.key,
    required this.controller,
    required this.target,
    required this.size,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final phase = controller.value;
        final start = Offset(size.width * 0.78, size.height * 0.72);
        final travel = Curves.easeOutCubic.transform(
          (phase / 0.45).clamp(0.0, 1.0),
        );
        final finger = Offset.lerp(start, target.center, travel)!;
        var pressScale = 1.0;
        if (phase > 0.42 && phase < 0.64) {
          final p = (phase - 0.42) / 0.22;
          pressScale = 1.0 - 0.28 * math.sin(p * math.pi);
        }
        final fingerOpacity = (phase / 0.08).clamp(0.0, 1.0);
        final ring1 = ((phase - 0.46) / 0.54).clamp(0.0, 1.0);
        final ring2 = ((phase - 0.56) / 0.44).clamp(0.0, 1.0);
        final targetRadius = math
            .max(18.0, target.shortestSide / 2)
            .clamp(18.0, 34.0);

        Widget ring(double p, Key key) {
          final radius = targetRadius + 34 * p;
          return Positioned(
            left: target.center.dx - radius,
            top: target.center.dy - radius,
            child: Opacity(
              opacity: p <= 0 ? 0 : (1 - p) * 0.55,
              child: Container(
                key: key,
                width: radius * 2,
                height: radius * 2,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(color: color, width: 2.5 - p * 1.2),
                ),
              ),
            ),
          );
        }

        return Stack(
          clipBehavior: Clip.none,
          children: [
            ring(ring1, const Key('tutorial-tap-ripple-1')),
            ring(ring2, const Key('tutorial-tap-ripple-2')),
            Positioned(
              left: finger.dx - 23,
              top: finger.dy - 23,
              child: Opacity(
                opacity: fingerOpacity,
                child: Transform.scale(
                  scale: pressScale,
                  child: Container(
                    key: const Key('tutorial-fake-finger'),
                    width: 46,
                    height: 46,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: color.withValues(alpha: 0.25),
                      border: Border.all(
                        color: Colors.white.withValues(alpha: 0.92),
                        width: 2,
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withValues(alpha: 0.22),
                          blurRadius: 10,
                          offset: const Offset(0, 3),
                        ),
                      ],
                    ),
                    alignment: Alignment.center,
                    child: Container(
                      width: 15,
                      height: 15,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: color.withValues(alpha: 0.9),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _TutorialScrimPainter extends CustomPainter {
  final Rect? targetRect;
  final Color scrimColor;
  final Color highlightColor;
  final double pulse;

  const _TutorialScrimPainter({
    required this.targetRect,
    required this.scrimColor,
    required this.highlightColor,
    required this.pulse,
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
    final rrect = RRect.fromRectAndRadius(holeRect, const Radius.circular(14));
    final hole = Path()..addRRect(rrect);
    final scrim = Path.combine(PathOperation.difference, screen, hole);
    canvas.drawPath(scrim, Paint()..color = scrimColor);
    final breathe = 0.5 + 0.5 * math.sin(pulse * math.pi * 2);
    canvas.drawRRect(
      rrect,
      Paint()
        ..style = PaintingStyle.fill
        ..color = highlightColor.withValues(alpha: 0.08 + 0.08 * breathe),
    );
    canvas.drawRRect(
      rrect,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.0 + breathe * 1.5
        ..color = highlightColor.withValues(alpha: 0.85 + 0.15 * breathe),
    );
  }

  @override
  bool shouldRepaint(covariant _TutorialScrimPainter oldDelegate) {
    return oldDelegate.targetRect != targetRect ||
        oldDelegate.scrimColor != scrimColor ||
        oldDelegate.highlightColor != highlightColor ||
        oldDelegate.pulse != pulse;
  }
}
