import os
import tempfile
import unittest

from open_ausbas import paths, sound


class TestSound(unittest.TestCase):
    def tearDown(self):
        paths._ROOT = getattr(self, "_old_root", paths._ROOT)

    def test_defaults_and_toggle(self):
        player = sound.SoundPlayer()
        self.assertTrue(player.enabled)
        player.set_enabled(False)
        self.assertFalse(player.enabled)
        player.set_enabled(True)
        self.assertTrue(player.enabled)

    def test_disabled_player_is_safe(self):
        player = sound.SoundPlayer(enabled=False)
        player.play("tap")
        player.play("success")
        player.play("delete")

    def test_headless_play_never_raises(self):
        self._old_root = paths._ROOT
        paths._ROOT = tempfile.mkdtemp()
        player = sound.SoundPlayer(enabled=True)
        for name in ("tap", "success", "delete", "not-a-sound"):
            player.play(name)

    def test_sound_files_bundled(self):
        for name in sound.SOUND_NAMES:
            path = paths.resource_path(
                "open_ausbas", "assets", "sounds", f"{name}.wav")
            self.assertTrue(os.path.exists(path), path)


if __name__ == "__main__":
    unittest.main()
