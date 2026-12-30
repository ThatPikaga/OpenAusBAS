"""Runtime-drawn icons for tabs and buttons (QPainter, no extra dependencies)."""
import os
import sys
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from . import theme

TAB_COLORS = {
    "categories": "#b87a2f",
    "income": "#1f9d78",
    "expenses": "#a8552b",
    "wages": "#a67c1a",
    "bas": "#4b699b",
    "reports": "#7a5aa8",
    "worksheets": "#0d775c",
    "calculator": "#ce842c",
    "help": "#9c7714",
    "health": "#2b7f8f",
}

def _luminance(color):
    """Relative luminance of a QColor for readable mark contrast decisions."""
    def linear(channel):
        channel /= 255.0
        return (channel / 12.92 if channel <= 0.03928
                else ((channel + 0.055) / 1.055) ** 2.4)
    return (0.2126 * linear(color.red()) + 0.7152 * linear(color.green())
            + 0.0722 * linear(color.blue()))


def _contrast_ratio(a, b):
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _glyph_ink(ink=None):
    """The requested ink, or the active theme's icon glyph colour."""
    if ink is not None:
        return ink
    c = theme.colors()
    return QColor(c.get("icon_glyph") or c["text"])


def _start(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pm, p


def _icon(pm):
    """Build a QIcon that keeps the same glyph in every widget state.

    Qt otherwise renders disabled/selected modes as empty or washed out, which
    would hide the black-on-yellow High Contrast icons on checked tabs or
    disabled controls.
    """
    icon = QIcon()
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Disabled,
                 QIcon.Mode.Active, QIcon.Mode.Selected):
        icon.addPixmap(pm, mode, QIcon.State.Off)
        icon.addPixmap(pm, mode, QIcon.State.On)
    return icon


def _star(p, cx, cy, r, inner=0.28, ink=None):
    ink = _glyph_ink(ink)
    pts = [(0, -r), (r * inner, -r * inner), (r, 0), (r * inner, r * inner),
           (0, r), (-r * inner, r * inner), (-r, 0), (-r * inner, -r * inner)]
    path = QPainterPath()
    path.moveTo(cx + pts[0][0], cy + pts[0][1])
    for x, y in pts[1:]:
        path.lineTo(cx + x, cy + y)
    path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ink)
    p.drawPath(path)


def _tray(p, s=64, ink=None):
    ink = _glyph_ink(ink)
    pen = QPen(ink, s * 0.075, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
               Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    path.moveTo(s * 0.20, s * 0.60)
    path.lineTo(s * 0.28, s * 0.78)
    path.lineTo(s * 0.72, s * 0.78)
    path.lineTo(s * 0.80, s * 0.60)
    p.drawPath(path)


def _arrow(p, s, up=False, y0=0.22, y1=0.56, ink=None):
    ink = _glyph_ink(ink)
    pen = QPen(ink, s * 0.085, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
               Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    x = s * 0.50
    top, bot = s * y0, s * y1
    if up:
        top, bot = bot, top
    p.drawLine(QPointF(x, top), QPointF(x, bot))
    tip = bot
    d = -1 if up else 1
    p.drawLine(QPointF(x, tip), QPointF(x - s * 0.14, tip - d * s * 0.14))
    p.drawLine(QPointF(x, tip), QPointF(x + s * 0.14, tip - d * s * 0.14))


def tab_icon(kind, size=64):
    """Coloured rounded-square glyph icon used on the tab bar.

    Tile and glyph colours come from the active theme's per-light/dark icon
    palette so every colour scheme gets a cohesive, readable set of icons.
    """
    c = theme.colors()
    icon_palette = c.get("icons") or TAB_COLORS
    color = QColor(icon_palette.get(kind, icon_palette.get(
        "worksheets", "#0a5a46")))
    glyph = QColor(c.get("icon_glyph") or c["text"])
    pm, p = _start(size)
    grad = QLinearGradient(0, 0, 0, size)
    grad.setColorAt(0.0, color.lighter(118))
    grad.setColorAt(1.0, color)
    tile = QRectF(3, 3, size - 6, size - 6)
    radius = size * 0.24
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(tile, radius, radius)
    # A thin contrasting ring keeps the tile distinct from the page and from
    # the selected tab/nav background (especially high-contrast yellow).
    ring_color = c.get("icon_ring")
    if ring_color:
        ring_pen = QPen(QColor(ring_color), max(2.0, size * 0.05),
                        Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin)
        p.setPen(ring_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        inset = max(1.0, size * 0.025)
        p.drawRoundedRect(tile.adjusted(inset, inset, -inset, -inset),
                          radius - inset, radius - inset)

    s = float(size)
    if kind == "categories":
        p.setBrush(glyph)
        for i, y in enumerate((0.28, 0.50, 0.72)):
            p.drawEllipse(QPointF(s * 0.24, s * y), s * 0.055, s * 0.055)
            p.drawRoundedRect(QRectF(s * 0.36, s * (y - 0.045), s * 0.40, s * 0.09),
                              s * 0.045, s * 0.045)
    elif kind == "income":
        _tray(p, s, glyph)
        _arrow(p, s, up=False, ink=glyph)
    elif kind == "expenses":
        _tray(p, s, glyph)
        _arrow(p, s, up=True, y0=0.56, y1=0.24, ink=glyph)
    elif kind == "wages":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glyph)
        p.drawEllipse(QPointF(s * 0.50, s * 0.32), s * 0.15, s * 0.15)
        body = QPainterPath()
        body.moveTo(s * 0.22, s * 0.80)
        body.cubicTo(s * 0.22, s * 0.56, s * 0.34, s * 0.50, s * 0.50, s * 0.50)
        body.cubicTo(s * 0.66, s * 0.50, s * 0.78, s * 0.56, s * 0.78, s * 0.80)
        body.closeSubpath()
        p.drawPath(body)
    elif kind == "bas":
        # magic wand + sparkles
        pen = QPen(glyph, s * 0.085, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.26, s * 0.74), QPointF(s * 0.60, s * 0.40))
        _star(p, s * 0.68, s * 0.32, s * 0.17, ink=glyph)
        _star(p, s * 0.36, s * 0.30, s * 0.09, ink=glyph)
        _star(p, s * 0.74, s * 0.64, s * 0.08, ink=glyph)
    elif kind == "reports":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glyph)
        p.drawEllipse(QPointF(s * 0.50, s * 0.52), s * 0.28, s * 0.28)
        # cut the top-right slice out with the tile colour
        p.setBrush(color)
        wedge = QPainterPath()
        wedge.moveTo(s * 0.50, s * 0.52)
        wedge.lineTo(s * 0.50, s * 0.24)
        wedge.arcTo(QRectF(s * 0.22, s * 0.24, s * 0.56, s * 0.56), 90, -90)
        wedge.closeSubpath()
        p.drawPath(wedge)
        p.setPen(QPen(color, s * 0.035))
        p.drawLine(QPointF(s * 0.50, s * 0.52), QPointF(s * 0.76, s * 0.52))
    elif kind == "worksheets":
        p.setPen(QPen(glyph, s * 0.08, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        roof = QPainterPath()
        roof.moveTo(s * 0.20, s * 0.50)
        roof.lineTo(s * 0.50, s * 0.24)
        roof.lineTo(s * 0.80, s * 0.50)
        p.drawPath(roof)
        p.drawLine(QPointF(s * 0.27, s * 0.52), QPointF(s * 0.27, s * 0.76))
        p.drawLine(QPointF(s * 0.73, s * 0.52), QPointF(s * 0.73, s * 0.76))
        p.drawLine(QPointF(s * 0.27, s * 0.76), QPointF(s * 0.73, s * 0.76))
    elif kind == "calculator":
        # A calculator: outline body, display strip and a 3x2 keypad plus a
        # wide zero key. This reads clearly even at 20 px in the tab bar.
        p.setPen(QPen(glyph, s * 0.07))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.12, s * 0.60, s * 0.76), s * 0.08, s * 0.08)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glyph)
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.20, s * 0.44, s * 0.14), s * 0.03, s * 0.03)
        for gy in (0.43, 0.57):
            for gx in (0.29, 0.45, 0.61):
                p.drawRoundedRect(QRectF(s * gx, s * gy, s * 0.10, s * 0.09),
                                  s * 0.02, s * 0.02)
        p.drawRoundedRect(QRectF(s * 0.29, s * 0.71, s * 0.26, s * 0.09),
                          s * 0.02, s * 0.02)
        # equals key
        p.drawRoundedRect(QRectF(s * 0.61, s * 0.71, s * 0.10, s * 0.09),
                          s * 0.02, s * 0.02)
    elif kind == "health":
        # A syringe (needle, hub, graduated barrel and plunger). Drawn tilted
        # up-right so it still reads at the 16-22 px tab/nav sizes.
        p.save()
        p.translate(s * 0.50, s * 0.50)
        p.rotate(45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glyph)
        # needle
        p.setPen(QPen(glyph, s * 0.065, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, -s * 0.36), QPointF(0, -s * 0.19))
        p.setPen(Qt.PenStyle.NoPen)
        # hub
        p.drawRoundedRect(QRectF(-s * 0.075, -s * 0.22, s * 0.15, s * 0.11),
                          s * 0.025, s * 0.025)
        # barrel with three graduation marks cut out of the left edge
        barrel = QPainterPath()
        barrel.addRoundedRect(QRectF(-s * 0.13, -s * 0.12, s * 0.26, s * 0.35),
                              s * 0.045, s * 0.045)
        for y in (-0.045, 0.025, 0.095):
            tick = QPainterPath()
            tick.addRect(QRectF(-s * 0.14, s * y, s * 0.095, s * 0.028))
            barrel = barrel.subtracted(tick)
        p.drawPath(barrel)
        # plunger rod and thumb flange
        p.drawRoundedRect(QRectF(-s * 0.04, s * 0.21, s * 0.08, s * 0.12),
                          s * 0.015, s * 0.015)
        p.drawRoundedRect(QRectF(-s * 0.115, s * 0.30, s * 0.23, s * 0.06),
                          s * 0.025, s * 0.025)
        p.restore()
    elif kind == "help":
        p.setPen(QPen(glyph, s * 0.08))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(s * 0.5, s * 0.5), s * 0.30, s * 0.30)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glyph)
        p.drawEllipse(QPointF(s * 0.5, s * 0.34), s * 0.055, s * 0.055)
        p.drawRoundedRect(QRectF(s * 0.46, s * 0.44, s * 0.08, s * 0.24), s * 0.03, s * 0.03)
    else:
        _star(p, s * 0.5, s * 0.5, s * 0.22, ink=glyph)

    p.end()
    return _icon(pm)


def theme_toggle_icon(color="#24324a", size=64):
    """A half-moon / half-sun glyph for the light/dark theme switch."""
    ink = QColor(color)
    pm, p = _start(size)
    s = float(size)
    p.setPen(QPen(ink, s * 0.065, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.38, s * 0.38)

    # Left half: crescent moon.
    moon = QPainterPath()
    moon.addEllipse(QPointF(s * 0.38, s * 0.50), s * 0.17, s * 0.17)
    cut = QPainterPath()
    cut.addEllipse(QPointF(s * 0.46, s * 0.43), s * 0.15, s * 0.15)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ink)
    p.drawPath(moon.subtracted(cut))

    # Right half: sun with short rays.
    cx, cy = s * 0.69, s * 0.50
    p.drawEllipse(QPointF(cx, cy), s * 0.085, s * 0.085)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(ink, s * 0.055, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap))
    for dx, dy in ((0, -1), (0.95, -0.31), (0.59, 0.81),
                   (-0.59, 0.81), (-0.95, -0.31)):
        p.drawLine(QPointF(cx + dx * s * 0.135, cy + dy * s * 0.135),
                   QPointF(cx + dx * s * 0.19, cy + dy * s * 0.19))
    p.end()
    return _icon(pm)


def action_icon(name, size=32, color=None):
    """Small monochrome outline glyph for buttons."""
    ink = QColor(color) if color else QColor(theme.colors()["text"])
    pm, p = _start(size)
    s = float(size)
    pen = QPen(ink, max(2.0, s * 0.10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
               Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "add":
        p.drawLine(QPointF(s * 0.5, s * 0.22), QPointF(s * 0.5, s * 0.78))
        p.drawLine(QPointF(s * 0.22, s * 0.5), QPointF(s * 0.78, s * 0.5))
    elif name == "edit":
        p.drawLine(QPointF(s * 0.26, s * 0.74), QPointF(s * 0.64, s * 0.24))
        p.drawLine(QPointF(s * 0.26, s * 0.74), QPointF(s * 0.36, s * 0.72))
        p.drawLine(QPointF(s * 0.36, s * 0.72), QPointF(s * 0.74, s * 0.32))
        p.drawLine(QPointF(s * 0.64, s * 0.24), QPointF(s * 0.74, s * 0.32))
    elif name == "delete":
        p.drawLine(QPointF(s * 0.24, s * 0.30), QPointF(s * 0.76, s * 0.30))
        p.drawLine(QPointF(s * 0.40, s * 0.30), QPointF(s * 0.42, s * 0.20))
        p.drawLine(QPointF(s * 0.42, s * 0.20), QPointF(s * 0.58, s * 0.20))
        p.drawLine(QPointF(s * 0.58, s * 0.20), QPointF(s * 0.60, s * 0.30))
        p.drawLine(QPointF(s * 0.30, s * 0.30), QPointF(s * 0.34, s * 0.78))
        p.drawLine(QPointF(s * 0.34, s * 0.78), QPointF(s * 0.66, s * 0.78))
        p.drawLine(QPointF(s * 0.66, s * 0.78), QPointF(s * 0.70, s * 0.30))
        p.drawLine(QPointF(s * 0.44, s * 0.42), QPointF(s * 0.45, s * 0.68))
        p.drawLine(QPointF(s * 0.56, s * 0.42), QPointF(s * 0.55, s * 0.68))
    elif name == "export":
        p.drawLine(QPointF(s * 0.5, s * 0.18), QPointF(s * 0.5, s * 0.60))
        p.drawLine(QPointF(s * 0.5, s * 0.60), QPointF(s * 0.34, s * 0.44))
        p.drawLine(QPointF(s * 0.5, s * 0.60), QPointF(s * 0.66, s * 0.44))
        p.drawLine(QPointF(s * 0.20, s * 0.74), QPointF(s * 0.80, s * 0.74))
        p.drawLine(QPointF(s * 0.20, s * 0.74), QPointF(s * 0.20, s * 0.64))
        p.drawLine(QPointF(s * 0.80, s * 0.74), QPointF(s * 0.80, s * 0.64))
    elif name == "import":
        p.drawLine(QPointF(s * 0.5, s * 0.16), QPointF(s * 0.5, s * 0.56))
        p.drawLine(QPointF(s * 0.5, s * 0.56), QPointF(s * 0.34, s * 0.40))
        p.drawLine(QPointF(s * 0.5, s * 0.56), QPointF(s * 0.66, s * 0.40))
        p.drawLine(QPointF(s * 0.18, s * 0.64), QPointF(s * 0.18, s * 0.80))
        p.drawLine(QPointF(s * 0.18, s * 0.80), QPointF(s * 0.82, s * 0.80))
        p.drawLine(QPointF(s * 0.82, s * 0.80), QPointF(s * 0.82, s * 0.64))
    elif name == "new":
        p.drawLine(QPointF(s * 0.5, s * 0.26), QPointF(s * 0.5, s * 0.74))
        p.drawLine(QPointF(s * 0.26, s * 0.5), QPointF(s * 0.74, s * 0.5))
        p.drawEllipse(QPointF(s * 0.5, s * 0.5), s * 0.36, s * 0.36)
    elif name == "save":
        p.drawLine(QPointF(s * 0.20, s * 0.54), QPointF(s * 0.42, s * 0.74))
        p.drawLine(QPointF(s * 0.42, s * 0.74), QPointF(s * 0.80, s * 0.26))
    elif name == "cancel":
        p.drawLine(QPointF(s * 0.26, s * 0.26), QPointF(s * 0.74, s * 0.74))
        p.drawLine(QPointF(s * 0.74, s * 0.26), QPointF(s * 0.26, s * 0.74))
    elif name == "csv":
        p.drawLine(QPointF(s * 0.22, s * 0.22), QPointF(s * 0.22, s * 0.78))
        p.drawLine(QPointF(s * 0.22, s * 0.78), QPointF(s * 0.78, s * 0.78))
        p.drawLine(QPointF(s * 0.36, s * 0.66), QPointF(s * 0.50, s * 0.44))
        p.drawLine(QPointF(s * 0.50, s * 0.44), QPointF(s * 0.64, s * 0.66))
    elif name == "pdf":
        p.drawRoundedRect(QRectF(s * 0.24, s * 0.18, s * 0.52, s * 0.64), s * 0.06, s * 0.06)
        p.drawLine(QPointF(s * 0.36, s * 0.40), QPointF(s * 0.64, s * 0.40))
        p.drawLine(QPointF(s * 0.36, s * 0.54), QPointF(s * 0.64, s * 0.54))
        p.drawLine(QPointF(s * 0.36, s * 0.68), QPointF(s * 0.54, s * 0.68))
    elif name == "exportall":
        p.drawLine(QPointF(s * 0.5, s * 0.16), QPointF(s * 0.5, s * 0.58))
        p.drawLine(QPointF(s * 0.5, s * 0.58), QPointF(s * 0.34, s * 0.42))
        p.drawLine(QPointF(s * 0.5, s * 0.58), QPointF(s * 0.66, s * 0.42))
        p.drawLine(QPointF(s * 0.20, s * 0.76), QPointF(s * 0.80, s * 0.76))
    elif name == "settings":
        for i, y in enumerate((0.30, 0.50, 0.70)):
            p.drawLine(QPointF(s * 0.18, s * y), QPointF(s * 0.82, s * y))
            cx = s * (0.38 if i == 0 else (0.62 if i == 1 else 0.46))
            p.setBrush(ink)
            p.drawEllipse(QPointF(cx, s * y), s * 0.075, s * 0.075)
            p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "folder":
        p.drawLine(QPointF(s * 0.14, s * 0.28), QPointF(s * 0.40, s * 0.28))
        p.drawLine(QPointF(s * 0.40, s * 0.28), QPointF(s * 0.48, s * 0.38))
        p.drawLine(QPointF(s * 0.48, s * 0.38), QPointF(s * 0.86, s * 0.38))
        p.drawLine(QPointF(s * 0.86, s * 0.38), QPointF(s * 0.86, s * 0.76))
        p.drawLine(QPointF(s * 0.86, s * 0.76), QPointF(s * 0.14, s * 0.76))
        p.drawLine(QPointF(s * 0.14, s * 0.76), QPointF(s * 0.14, s * 0.28))
    elif name in ("checkbox", "checkbox_checked"):
        box = QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64)
        p.drawRoundedRect(box, s * 0.12, s * 0.12)
        if name == "checkbox_checked":
            if _luminance(ink) < 0.05:
                # Pure black ink (e.g. High Contrast selected rows) stays an
                # outline box with a black tick so it never puts white or
                # yellow detail on a yellow surface.
                p.setPen(QPen(ink, max(2.2, s * 0.12),
                              Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                              Qt.PenJoinStyle.RoundJoin))
                p.drawLine(QPointF(s * 0.32, s * 0.52),
                           QPointF(s * 0.45, s * 0.66))
                p.drawLine(QPointF(s * 0.45, s * 0.66),
                           QPointF(s * 0.70, s * 0.35))
            else:
                p.setBrush(ink)
                p.drawRoundedRect(box, s * 0.12, s * 0.12)
                c = theme.colors()
                mark = QColor(c["surface"])
                if _contrast_ratio(ink, mark) < 3.0:
                    for key in ("accent", "accent_dark", "text", "bg",
                                "selected_tab_bg"):
                        candidate = QColor(c.get(key, c["surface"]))
                        if _contrast_ratio(ink, candidate) >= 3.0:
                            mark = candidate
                            break
                p.setPen(QPen(mark, max(2.2, s * 0.12),
                              Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                              Qt.PenJoinStyle.RoundJoin))
                p.drawLine(QPointF(s * 0.32, s * 0.52),
                           QPointF(s * 0.45, s * 0.66))
                p.drawLine(QPointF(s * 0.45, s * 0.66),
                           QPointF(s * 0.70, s * 0.35))
    p.end()
    return _icon(pm)


def _cache_dir():
    """A writable folder for the small PNGs that Qt style sheets must load."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Caches")
    else:
        base = (os.environ.get("XDG_CACHE_HOME")
                or os.path.join(os.path.expanduser("~"), ".cache"))
    path = os.path.join(base, "OpenAusBAS")
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        path = os.path.join(tempfile.gettempdir(), "OpenAusBAS")
        os.makedirs(path, exist_ok=True)
        return path


def chevron_png(color="#24324a", size=48, up=False):
    """A chevron arrow written to a PNG, for QComboBox::down-arrow in QSS.

    Qt style sheets can only show an image from a file, so the glyph is drawn
    once and cached (a 48px file scaled down stays crisp on HiDPI screens).
    """
    ink = QColor(color)
    tail = "up" if up else "down"
    path = os.path.join(_cache_dir(), f"chevron-{tail}-{ink.name()[1:]}.png")
    if os.path.exists(path):
        return path
    pm, p = _start(size)
    s = float(size)
    p.setPen(QPen(ink, max(2.0, s * 0.14), Qt.PenStyle.SolidLine,
                   Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if up:
        p.drawLine(QPointF(s * 0.22, s * 0.60), QPointF(s * 0.50, s * 0.35))
        p.drawLine(QPointF(s * 0.50, s * 0.35), QPointF(s * 0.78, s * 0.60))
    else:
        p.drawLine(QPointF(s * 0.22, s * 0.40), QPointF(s * 0.50, s * 0.65))
        p.drawLine(QPointF(s * 0.50, s * 0.65), QPointF(s * 0.78, s * 0.40))
    p.end()
    pm.save(path, "PNG")
    return path
