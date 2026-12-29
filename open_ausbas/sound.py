"""Subtle UI sound effects (optional, safe on headless machines).

Uses PySide6.QtMultimedia.QSoundEffect for the bundled WAV files and falls
back to QApplication.beep() (or silence) when multimedia/audio is unavailable.
"""
import os

from . import paths

SOUND_NAMES = ("tap", "success", "delete")
DEFAULT_VOLUME = 0.35


class SoundPlayer:
    def __init__(self, enabled=True):
        self._enabled = bool(enabled)
        self._effects = {}
        self._loaded = False

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _load_effects(self):
        if self._loaded:
            return
        self._loaded = True
        try:
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app is None:
                return
            # Offscreen/minimal Qt platforms (tests, CI) have no audio; stay quiet.
            try:
                if QGuiApplication.platformName() in ("offscreen", "minimal"):
                    return
            except Exception:
                pass
        except Exception:
            return
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect
        except Exception:
            return
        for name in SOUND_NAMES:
            try:
                path = paths.resource_path(
                    "open_ausbas", "assets", "sounds", f"{name}.wav")
                if not os.path.exists(path):
                    continue
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(path))
                effect.setVolume(DEFAULT_VOLUME)
                self._effects[name] = effect
            except Exception:
                continue

    def play(self, name: str = "tap") -> None:
        if not self._enabled:
            return
        try:
            self._load_effects()
            effect = self._effects.get(name)
            if effect is not None:
                effect.play()
                return
            self._beep()
        except Exception:
            try:
                self._beep()
            except Exception:
                pass

    @staticmethod
    def _beep():
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app is not None:
                app.beep()
        except Exception:
            pass
