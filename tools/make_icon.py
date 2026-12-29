#!/usr/bin/env python3
"""Regenerate the OpenAusBAS-Desktop app icons from the dark blue & gold master.

The master artwork is `open_ausbas/assets/icon_master.png` (the gold kangaroo
head on the deep blue-teal rounded square, shared with the OpenAusBAS mobile
app). Run:
    QT_QPA_PLATFORM=offscreen python3 tools/make_icon.py
Writes open_ausbas/assets/icon_{1024,512,256,128,64}.png and (on macOS)
OpenAusBAS.app/Contents/Resources/AppIcon.icns via iconutil.
"""
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "open_ausbas", "assets")
MASTER = os.path.join(ASSETS, "icon_master.png")


def scaled(src, px):
    return src.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio,
                      Qt.TransformationMode.SmoothTransformation)


def main():
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    src = QImage(MASTER)
    if src.isNull():
        print("could not read", MASTER)
        return 1
    os.makedirs(ASSETS, exist_ok=True)
    for size in (1024, 512, 256, 128, 64):
        out = os.path.join(ASSETS, f"icon_{size}.png")
        scaled(src, size).save(out)
        print("Wrote", out)

    if sys.platform == "darwin":
        iconset = os.path.join(ROOT, "tools", "AppIcon.iconset")
        os.makedirs(iconset, exist_ok=True)
        pairs = [(16, "icon_16x16.png"), (32, "icon_16x16@2x.png"),
                 (32, "icon_32x32.png"), (64, "icon_32x32@2x.png"),
                 (128, "icon_128x128.png"), (256, "icon_128x128@2x.png"),
                 (256, "icon_256x256.png"), (512, "icon_256x256@2x.png"),
                 (512, "icon_512x512.png"), (1024, "icon_512x512@2x.png")]
        for px, name in pairs:
            scaled(src, px).save(os.path.join(iconset, name))
        res_dir = os.path.join(ROOT, "OpenAusBAS.app", "Contents", "Resources")
        os.makedirs(res_dir, exist_ok=True)
        icns = os.path.join(res_dir, "AppIcon.icns")
        try:
            subprocess.run(["iconutil", "-c", "icns", iconset, "-o", icns], check=True)
            print("Wrote", icns)
        except (OSError, subprocess.CalledProcessError) as e:
            print("iconutil failed:", e)
        shutil.rmtree(iconset, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
