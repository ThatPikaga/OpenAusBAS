#!/usr/bin/env python3
"""Generate the OpenAusBAS app icon: a kangaroo holding a briefcase.

Draws with QPainter (PyQt6) so there are no extra dependencies. Run:
    .venv/bin/python tools/make_icon.py
Writes open_ausbas/assets/icon_{1024,512,256,128,64}.png and (on macOS)
OpenAusBAS.app/Contents/Resources/AppIcon.icns via iconutil.
"""
import os
import subprocess
import sys

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QGuiApplication, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPixmap)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "open_ausbas", "assets")

FUR = QColor("#d8974a")
FUR_DARK = QColor("#b87a2f")
FUR_LIGHT = QColor("#f2d8a4")
OUTLINE = QColor("#7d4f1c")
CASE = QColor("#24324a")
CASE_HI = QColor("#33486b")
GOLD = QColor("#f2c14e")


def _leaf(p, outline, fill, pts):
    path = QPainterPath()
    path.moveTo(*pts[0])
    path.cubicTo(*pts[1], *pts[2], *pts[3])
    path.cubicTo(*pts[4], *pts[5], *pts[6])
    path.closeSubpath()
    p.setPen(QPen(outline, 12))
    p.setBrush(fill)
    p.drawPath(path)


def draw_kangaroo(p):
    # ground shadow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 55))
    p.drawEllipse(QPointF(520, 892), 310, 36)

    pen = QPen(OUTLINE, 12)

    # ---- tail -----------------------------------------------------------
    tail = QPainterPath()
    tail.moveTo(370, 690)
    tail.cubicTo(210, 675, 95, 745, 78, 868)
    tail.cubicTo(160, 838, 285, 822, 385, 792)
    tail.closeSubpath()
    p.setPen(pen)
    p.setBrush(FUR_DARK)
    p.drawPath(tail)

    # ---- far foot -------------------------------------------------------
    p.setPen(pen)
    p.setBrush(FUR_DARK)
    p.drawRoundedRect(QRectF(360, 838, 330, 66), 33, 33)

    # ---- hind leg / haunch ---------------------------------------------
    p.setPen(pen)
    p.setBrush(FUR)
    p.drawEllipse(QRectF(330, 590, 265, 265))
    p.setBrush(FUR_DARK)
    p.drawRoundedRect(QRectF(400, 842, 330, 64), 32, 32)

    # ---- body / torso ---------------------------------------------------
    body = QPainterPath()
    body.moveTo(600, 380)
    body.cubicTo(735, 405, 760, 560, 675, 668)
    body.cubicTo(605, 755, 480, 800, 375, 772)
    body.cubicTo(285, 748, 290, 660, 360, 595)
    body.cubicTo(440, 520, 490, 405, 600, 380)
    body.closeSubpath()
    p.setPen(pen)
    p.setBrush(FUR)
    p.drawPath(body)

    # belly
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(FUR_LIGHT)
    p.drawEllipse(QPointF(555, 590), 78, 118)

    # pouch line
    p.setPen(QPen(OUTLINE, 9))
    p.setBrush(Qt.BrushStyle.NoBrush)
    pouch = QPainterPath()
    pouch.moveTo(470, 640)
    pouch.cubicTo(540, 690, 600, 690, 652, 640)
    p.drawPath(pouch)

    # ---- head -----------------------------------------------------------
    head = QPainterPath()
    head.moveTo(600, 300)
    head.cubicTo(690, 262, 770, 300, 800, 350)
    head.cubicTo(822, 388, 800, 425, 748, 430)
    head.cubicTo(672, 438, 598, 402, 584, 348)
    head.closeSubpath()
    p.setPen(pen)
    p.setBrush(FUR)
    p.drawPath(head)

    # ears
    _leaf(p, OUTLINE, FUR_DARK,
          [(602, 312), (585, 225), (585, 150), (604, 128),
           (640, 160), (664, 240), (672, 310)])
    _leaf(p, OUTLINE, FUR,
          [(652, 310), (655, 215), (676, 148), (704, 138),
           (730, 180), (722, 262), (712, 320)])
    # inner ear
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(FUR_LIGHT)
    _leaf(p, QColor(0, 0, 0, 0), FUR_LIGHT,
          [(668, 300), (670, 225), (686, 178), (700, 175),
           (712, 205), (706, 262), (700, 305)])

    # snout / nose / eye
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3a2410"))
    p.drawEllipse(QPointF(804, 356), 15, 11)
    p.setPen(QPen(OUTLINE, 6))
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(720, 330), 17, 17)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2a1a0a"))
    p.drawEllipse(QPointF(726, 330), 9, 9)
    # smile
    p.setPen(QPen(OUTLINE, 6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    smile = QPainterPath()
    smile.moveTo(790, 385)
    smile.cubicTo(770, 398, 750, 398, 735, 390)
    p.drawPath(smile)

    # ---- arm reaching to the briefcase ----------------------------------
    arm = QPainterPath()
    arm.moveTo(628, 505)
    arm.cubicTo(680, 520, 750, 548, 800, 578)
    p.setPen(QPen(OUTLINE, 46, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(arm)
    p.setPen(QPen(FUR, 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(arm)

    # ---- briefcase -------------------------------------------------------
    # handle
    handle = QPainterPath()
    handle.moveTo(800, 636)
    handle.cubicTo(800, 588, 824, 578, 848, 578)
    handle.cubicTo(872, 578, 896, 588, 896, 636)
    p.setPen(QPen(QColor("#18233a"), 20, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(handle)

    # case body
    p.setPen(QPen(QColor("#16213a"), 10))
    p.setBrush(CASE)
    p.drawRoundedRect(QRectF(742, 634, 214, 166), 22, 22)
    # top highlight band
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(CASE_HI)
    p.drawRoundedRect(QRectF(752, 644, 194, 42), 14, 14)
    # flap line
    p.setPen(QPen(QColor("#16213a"), 5))
    p.drawLine(752, 688, 946, 688)
    # clasps
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(GOLD)
    p.drawRoundedRect(QRectF(782, 676, 36, 30), 6, 6)
    p.drawRoundedRect(QRectF(880, 676, 36, 30), 6, 6)
    # centre lock
    p.setBrush(QColor("#f7d87a"))
    p.drawRoundedRect(QRectF(830, 710, 38, 34), 8, 8)
    p.setBrush(QColor("#16213a"))
    p.drawEllipse(QPointF(849, 725), 6, 6)

    # paw over the handle
    p.setPen(QPen(OUTLINE, 8))
    p.setBrush(FUR)
    p.drawEllipse(QPointF(800, 578), 26, 24)


def render(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 1024.0, size / 1024.0)

    # rounded-square background
    grad = QLinearGradient(0, 0, 1024, 1024)
    grad.setColorAt(0.0, QColor("#1f9d78"))
    grad.setColorAt(1.0, QColor("#0a5a46"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(QRectF(28, 28, 968, 968), 200, 200)

    # soft sun disc
    p.setBrush(QColor(255, 255, 255, 26))
    p.drawEllipse(QPointF(540, 360), 240, 240)

    draw_kangaroo(p)
    p.end()
    return pm


def main():
    os.makedirs(ASSETS, exist_ok=True)
    global _app
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    for size in (1024, 512, 256, 128, 64):
        pm = render(size)
        out = os.path.join(ASSETS, f"icon_{size}.png")
        pm.save(out)
        print("Wrote", out)

    if sys.platform == "darwin":
        # build .icns with iconutil
        iconset = os.path.join(ROOT, "tools", "AppIcon.iconset")
        os.makedirs(iconset, exist_ok=True)
        mapping = {16: "icon_16x16.png", 32: "icon_16x16@2x.png",
                   32.5: "icon_32x32.png"}
        pairs = [(16, "icon_16x16.png"), (32, "icon_16x16@2x.png"),
                 (32, "icon_32x32.png"), (64, "icon_32x32@2x.png"),
                 (128, "icon_128x128.png"), (256, "icon_128x128@2x.png"),
                 (256, "icon_256x256.png"), (512, "icon_256x256@2x.png"),
                 (512, "icon_512x512.png"), (1024, "icon_512x512@2x.png")]
        cache = {}
        for px, name in pairs:
            if px not in cache:
                cache[px] = render(px)
            cache[px].save(os.path.join(iconset, name))
        res_dir = os.path.join(ROOT, "OpenAusBAS.app", "Contents", "Resources")
        os.makedirs(res_dir, exist_ok=True)
        icns = os.path.join(res_dir, "AppIcon.icns")
        try:
            subprocess.run(["iconutil", "-c", "icns", iconset, "-o", icns], check=True)
            print("Wrote", icns)
        except (OSError, subprocess.CalledProcessError) as e:
            print("iconutil failed:", e)
        import shutil
        shutil.rmtree(iconset, ignore_errors=True)


if __name__ == "__main__":
    main()
