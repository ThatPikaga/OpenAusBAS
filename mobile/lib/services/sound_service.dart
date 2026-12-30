import 'dart:async';

import 'package:audioplayers/audioplayers.dart';

enum AppSound { tap, success, delete }

extension AppSoundInfo on AppSound {
  /// Asset path relative to Flutter's `assets/` folder, as audioplayers expects.
  String get assetPath => switch (this) {
        AppSound.tap => 'sounds/tap.wav',
        AppSound.success => 'sounds/success.wav',
        AppSound.delete => 'sounds/delete.wav',
      };

  String get fileName => switch (this) {
        AppSound.tap => 'tap.wav',
        AppSound.success => 'success.wav',
        AppSound.delete => 'delete.wav',
      };
}

/// Plays short UI sounds when the setting is on. Failures (including missing
/// audio plugins in tests) are swallowed so the interface never depends on
/// sound.
class SoundService {
  AudioPlayer? _player;
  bool _disposed = false;
  Future<void> _lastPlay = Future.value();

  Future<void> play(AppSound sound) {
    if (_disposed) return Future.value();
    final next = _lastPlay.then((_) => _playNow(sound));
    _lastPlay = next.catchError((_) {});
    return _lastPlay;
  }

  Future<void> _playNow(AppSound sound) async {
    if (_disposed) return;
    try {
      final player = _player ??= AudioPlayer();
      await player.stop();
      await player.setVolume(0.35);
      await player.play(AssetSource(sound.assetPath), volume: 0.35);
    } catch (_) {
      // Sound is decorative; missing plugins or audio devices are fine.
    }
  }

  void dispose() {
    _disposed = true;
    final player = _player;
    _player = null;
    if (player != null) {
      unawaited(player.dispose().catchError((_) {}));
    }
  }
}
