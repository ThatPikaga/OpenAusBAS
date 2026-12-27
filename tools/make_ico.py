#!/usr/bin/env python3
"""Generate open_ausbas/assets/icon.ico from the original kangaroo artwork.

Windows PyInstaller builds use this .ico. Run:
    QT_QPA_PLATFORM=offscreen .venv/bin/python tools/make_ico.py
"""
import os
import struct
import sys

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PyQt6.QtGui import QGuiApplication, QImage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "open_ausbas", "assets")
SIZES = (16, 24, 32, 48, 64, 128, 256)


def png_bytes(img):
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(data)


def main():
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    src = QImage(os.path.join(ASSETS, "icon_1024.png"))
    if src.isNull():
        print("could not read icon_1024.png")
        return 1

    entries = []
    for size in SIZES:
        img = src.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        entries.append((size, png_bytes(img)))

    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = b""
    blobs = b""
    for size, blob in entries:
        dim = 0 if size >= 256 else size
        directory += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32,
                                 len(blob), offset)
        offset += len(blob)
        blobs += blob

    out = os.path.join(ASSETS, "icon.ico")
    with open(out, "wb") as f:
        f.write(header + directory + blobs)
    print("Wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
