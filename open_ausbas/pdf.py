"""Minimal dependency-free PDF writer (PDF 1.4, Helvetica).

Used for BAS summaries and transaction/report tables so PDF export works from
both the CLI and the GUI without Qt or third-party packages. Every page gets
the OpenAusBAS branding footer (app icon, name, version, print time, URL) via
``brand_footer``; the icon is a PNG decoded with the standard library.

Text is measured with the standard Helvetica and Helvetica-Bold AFM widths, so
wrapping, right alignment and column sizing match what the viewer draws.
"""
import functools
import struct
import zlib
from datetime import datetime

from . import __app_name__, __version__, paths
from . import bas as bas_mod

PAGE_W, PAGE_H = 595.0, 842.0  # A4 points
M_LEFT, M_RIGHT, M_TOP, M_BOTTOM = 42.0, 42.0, 48.0, 86.0  # M_BOTTOM: keep clear of the footer
GRID_MARGIN = 36.0             # side margin for bordered tables
# Footer, measured from the bottom edge: a rule, the branding block (app icon on
# the left, text on the right), then the page title and "Page N of M" line.
FOOTER_RULE = 74.0
FOOTER_BASELINE = 20.0
BRAND_ICON_SIZE = 34.0
BRAND_ICON_TOP = 68.0          # top edge of the icon, from the bottom edge
BRAND_TEXT_X = M_LEFT + BRAND_ICON_SIZE + 9.0
BRAND_URL = "https://github.com/ThatPikaga/OpenAusBAS"
ICON_FILE = ("open_ausbas", "assets", "icon_128.png")

_WINANSI = {
    "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2022": "*", "\u2713": "v",
    "\u2717": "x", "\u2192": "->", "\u2264": "<=", "\u2265": ">=",
    "\u00d7": "x", "\u00f7": "/", "\u2026": "...",
}

# Helvetica / Helvetica-Bold advance widths for ASCII 32..126 (1/1000 em).
_HELV = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
)
_HELV_BOLD = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584,
)
_UNKNOWN_W = 556

# Cell styling for bordered tables.
_PAD_X, _PAD_Y = 3.0, 3.0
_CELL_GRAY, _HEAD_FILL, _TOTAL_FILL = 0.5, 0.88, 0.94
_SIZES = (7.5, 7.0, 6.5, 6.0)  # body font sizes tried, largest first
_MIN_TEXT_COL = 55.0           # points kept for each text column when shrinking
_FIT_EPS = 0.05                # tolerance for float rounding when fitting text


def _clean(s):
    """Map text to the Latin-1 subset the built-in fonts can draw, one line."""
    s = str(s)
    for k, v in _WINANSI.items():
        s = s.replace(k, v)
    s = s.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return "".join("?" if (ord(ch) > 255 or ord(ch) < 32) else ch for ch in s)


def _esc(s):
    s = _clean(s)
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def text_width(s, size=10.0, bold=False):
    """Advance width of ``s`` in points, using Helvetica metrics."""
    table = _HELV_BOLD if bold else _HELV
    total = 0
    for ch in _clean(s):
        code = ord(ch)
        total += table[code - 32] if 32 <= code <= 126 else _UNKNOWN_W
    return total * size / 1000.0


# ---------------------------------------------------------------------------
# PNG decoding for image XObjects. Standard library only: zlib for the
# DEFLATE stream and struct for the chunk headers. Supports every colour type
# and bit depth in the PNG spec, all five scanline filters, palette
# transparency (tRNS) and colour-key transparency. Interlaced files are rejected.
# ---------------------------------------------------------------------------
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}          # colour type -> samples/pixel
_PNG_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8),
               4: (8, 16), 6: (8, 16)}


class PNGImage:
    """8-bit RGB pixels (row-major, 3 bytes each) and optional 8-bit alpha."""

    def __init__(self, width, height, rgb, alpha=None):
        self.width = width
        self.height = height
        self.rgb = rgb
        self.alpha = alpha


def _unfilter(raw, height, stride, bpp):
    """Undo the per-scanline PNG filters; returns the packed pixel rows."""
    out = bytearray(height * stride)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        if pos >= len(raw):
            raise ValueError("PNG image data is truncated")
        ftype = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += stride + 1
        if len(line) != stride:
            raise ValueError("PNG image data is truncated")
        if ftype == 1:            # Sub
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:          # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:          # Average
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + (left + prev[i]) // 2) & 0xFF
        elif ftype == 4:          # Paeth
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            raise ValueError(f"unknown PNG filter type {ftype}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return out


def _samples(row, count, depth):
    """Sample values of one packed scanline at full depth (16-bit kept whole)."""
    if depth == 8:
        return list(row[:count])
    if depth == 16:
        return [(row[2 * i] << 8) | row[2 * i + 1] for i in range(count)]
    mask = (1 << depth) - 1
    out = []
    for byte in row:
        for shift in range(8 - depth, -1, -depth):
            out.append((byte >> shift) & mask)
    return out[:count]


def _to8(v, depth):
    if depth == 16:
        return v >> 8
    if depth == 8:
        return v
    return v * 255 // ((1 << depth) - 1)


def decode_png(data):
    """Decode PNG bytes to a ``PNGImage`` (8 bits per channel)."""
    if data[:8] != _PNG_SIG:
        raise ValueError("not a PNG file")
    pos, ihdr, plte, trns, idat = 8, None, None, None, []
    while pos + 12 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if len(body) != length or pos + 12 + length > len(data):
            raise ValueError("PNG chunk is truncated")
        (crc,) = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        if zlib.crc32(ctype + body) & 0xFFFFFFFF != crc:
            raise ValueError(f"PNG {ctype!r} chunk fails its CRC")
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif ctype == b"PLTE":
            plte = body
        elif ctype == b"tRNS":
            trns = body
        elif ctype == b"IDAT":
            idat.append(body)
        elif ctype == b"IEND":
            break
    if ihdr is None or not idat:
        raise ValueError("PNG has no header or image data")
    width, height, depth, color, compression, method, interlace = ihdr
    if color not in _PNG_CHANNELS or depth not in _PNG_DEPTHS[color]:
        raise ValueError(f"unsupported PNG colour type {color} / depth {depth}")
    if compression or method or interlace:
        raise ValueError("unsupported PNG (interlaced or non-standard)")
    if color == 3 and plte is None:
        raise ValueError("palette PNG without PLTE")
    channels = _PNG_CHANNELS[color]
    stride = (width * channels * depth + 7) // 8
    bpp = max(1, channels * depth // 8)
    packed = _unfilter(zlib.decompress(b"".join(idat)), height, stride, bpp)

    palette = [tuple(plte[i:i + 3]) for i in range(0, len(plte or b""), 3)]
    pal_alpha = list(trns or b"") if color == 3 else []
    key = None
    if color in (0, 2) and trns:
        key = list(struct.unpack(f">{len(trns) // 2}H", trns))

    rgb = bytearray()
    alpha = bytearray()
    for y in range(height):
        row = packed[y * stride:(y + 1) * stride]
        vals = _samples(row, width * channels, depth)
        for x in range(width):
            px = vals[x * channels:(x + 1) * channels]
            if color == 3:
                idx = px[0]
                if idx >= len(palette):
                    raise ValueError("PNG palette index out of range")
                r, g, b = palette[idx]
                a = pal_alpha[idx] if idx < len(pal_alpha) else 255
            elif color in (0, 4):
                r = g = b = _to8(px[0], depth)
                if color == 4:
                    a = _to8(px[1], depth)
                else:
                    a = 0 if key and px[0] == key[0] else 255
            else:
                r, g, b = (_to8(v, depth) for v in px[:3])
                if color == 6:
                    a = _to8(px[3], depth)
                else:
                    a = 0 if key and px[:3] == key else 255
            rgb += bytes((r, g, b))
            alpha.append(a)
    has_alpha = any(v != 255 for v in alpha)
    return PNGImage(width, height, bytes(rgb), bytes(alpha) if has_alpha else None)


@functools.lru_cache(maxsize=1)
def brand_icon():
    """The app icon (128 px) decoded once per process."""
    with open(paths.resource_path(*ICON_FILE), "rb") as f:
        return decode_png(f.read())


def _image_object(width, height, space, samples, compress, smask=None):
    """Body of an image XObject (or soft mask) stream, Flate-compressed."""
    data = zlib.compress(samples, 9) if compress else samples
    filt = " /Filter /FlateDecode" if compress else ""
    mask = f" /SMask {smask} 0 R" if smask is not None else ""
    head = (f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
            f"/ColorSpace /{space} /BitsPerComponent 8{filt}{mask} "
            f"/Length {len(data)} >>\nstream\n").encode()
    return head + data + b"\nendstream"


class PDF:
    def __init__(self, width=PAGE_W, height=PAGE_H):
        self.w = float(width)
        self.h = float(height)
        self.pages = []
        self.images = []        # PNGImage objects, one XObject each (see image())
        self.title = ""
        self.subject = ""
        self.compress = True
        self._draw_to = -1      # page index that _op appends to (-1 = last page)

    def new_page(self):
        self.pages.append([])
        return len(self.pages) - 1

    def _op(self, s):
        if not self.pages:
            self.new_page()
        self.pages[self._draw_to].append(s.encode("latin-1", "replace"))

    def image(self, x, y_top, w, h, img):
        """Draw a decoded PNG (``decode_png``) with its top-left corner at (x, y_top).

        The same image object is shared by every use in this document.
        """
        name = f"Im{self._image_index(img) + 1}"
        self._op(f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {self.h - y_top - h:.2f} cm /{name} Do Q")

    def _image_index(self, img):
        for i, other in enumerate(self.images):
            if other is img or (other.width, other.height, other.rgb, other.alpha) == (
                    img.width, img.height, img.rgb, img.alpha):
                return i
        self.images.append(img)
        return len(self.images) - 1

    def text(self, x, y_top, s, size=10.0, bold=False, gray=0.0):
        """Draw text with its baseline at ``y_top`` (distance from the top edge)."""
        font = "F2" if bold else "F1"
        y = self.h - y_top
        self._op(f"BT /{font} {size:.1f} Tf {gray:.3f} g 1 0 0 1 {x:.2f} {y:.2f} Tm "
                 f"({_esc(s)}) Tj ET")

    def text_right(self, x_right, y_top, s, size=10.0, bold=False, gray=0.0):
        self.text(x_right - text_width(s, size, bold), y_top, s, size=size,
                  bold=bold, gray=gray)

    def line(self, x1, y1_top, x2, y2_top, width=0.5, gray=0.55):
        self._op(f"{gray:.3f} G {width:.2f} w {x1:.2f} {self.h - y1_top:.2f} m "
                 f"{x2:.2f} {self.h - y2_top:.2f} l S")

    def rect(self, x, y_top, w, h, fill_gray=None, stroke_gray=None, line_width=0.5):
        """Draw a (optionally filled and/or stroked) rectangle."""
        y = self.h - y_top - h
        ops = []
        if fill_gray is not None:
            ops.append(f"{fill_gray:.3f} g")
        if stroke_gray is not None:
            ops.append(f"{stroke_gray:.3f} G {line_width:.2f} w")
        ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re")
        if fill_gray is not None and stroke_gray is not None:
            ops.append("B")
        elif fill_gray is not None:
            ops.append("f")
        else:
            ops.append("S")
        self._op(" ".join(ops))

    def finish(self, title):
        """Add the shared footer to every page and set the document title.

        Every page gets the OpenAusBAS branding block (see ``brand_footer``) and
        the title on the left with ``Page N of M`` on the right.
        """
        self.title = title
        n = len(self.pages)
        stamp = _print_stamp(datetime.now())
        for i in range(n):
            self._draw_to = i
            label = f"Page {i + 1} of {n}"
            label_w = text_width(label, 7.5)
            room = self.w - M_LEFT - M_RIGHT - label_w - 12
            shown = _fit_text(title, room, 7.0)
            base = self.h - FOOTER_BASELINE
            self.text(M_LEFT, base, shown, size=7.0, gray=0.45)
            self.text_right(self.w - M_RIGHT, base, label, size=7.5, gray=0.45)
            brand_footer(self, stamp)
        self._draw_to = -1

    def save(self, path):
        if not self.pages:
            self.new_page()
        n = len(self.pages)
        f1, f2 = 3 + 2 * n, 4 + 2 * n
        objs = {}
        kids = []
        info_num = 5 + 2 * n
        # Image XObjects (and their soft masks) follow the info dictionary.
        image_refs = []
        next_num = info_num + 1
        for img in self.images:
            num = next_num
            next_num += 1
            smask = None
            if img.alpha is not None:
                smask = next_num
                next_num += 1
            image_refs.append((num, smask))
        xobjects = " ".join(f"/Im{i + 1} {num} 0 R" for i, (num, _s) in enumerate(image_refs))
        xobject_res = f" /XObject << {xobjects} >>" if image_refs else ""
        for i, ops in enumerate(self.pages):
            pid, cid = 3 + 2 * i, 4 + 2 * i
            kids.append(pid)
            content = b"\n".join(ops)
            if self.compress and len(content) > 512:
                content = zlib.compress(content, 9)
                filt = b" /Filter /FlateDecode"
            else:
                filt = b""
            objs[cid] = (b"<< /Length " + str(len(content)).encode() + filt
                         + b" >>\nstream\n" + content + b"\nendstream")
            objs[pid] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.w:.0f} {self.h:.0f}] "
                         f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >>{xobject_res} >> "
                         f"/Contents {cid} 0 R >>").encode()
        for img, (num, smask) in zip(self.images, image_refs):
            if smask is not None:
                objs[smask] = _image_object(img.width, img.height, "DeviceGray",
                                            img.alpha, self.compress)
            objs[num] = _image_object(img.width, img.height, "DeviceRGB", img.rgb,
                                      self.compress, smask=smask)
        objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objs[2] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] "
                   f"/Count {n} >>").encode()
        objs[f1] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        objs[f2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        objs[info_num] = (
            f"<< /Title ({_esc(self.title)}) /Author ({_esc(__app_name__)}) "
            f"/Creator ({_esc(__app_name__)} {__version__}) "
            f"/CreationDate (D:{datetime.now():%Y%m%d%H%M%S}) >>"
        ).encode("latin-1", "replace")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for num in sorted(objs):
            offsets[num] = len(out)
            out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
        xref_pos = len(out)
        maxnum = max(objs)
        out += f"xref\n0 {maxnum + 1}\n".encode() + b"0000000000 65535 f \n"
        for num in range(1, maxnum + 1):
            if num in offsets:
                out += f"{offsets[num]:010d} 00000 n \n".encode()
            else:
                out += b"0000000000 65535 f \n"
        out += (f"trailer\n<< /Size {maxnum + 1} /Root 1 0 R "
                f"/Info {info_num} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n").encode()
        with open(path, "wb") as f:
            f.write(out)


# ---------------------------------------------------------------------------
class _Cursor:
    def __init__(self, pdf):
        self.pdf = pdf
        self.pdf.new_page()
        self.y = M_TOP
        self.page_no = 1

    def new_page(self):
        self.pdf.new_page()
        self.y = M_TOP
        self.page_no += 1

    def ensure(self, h):
        if self.y + h > self.pdf.h - M_BOTTOM:
            self.new_page()


def _fit_text(s, max_w, size, bold=False):
    """Shorten ``s`` with an ellipsis so it fits within ``max_w`` points."""
    s = _clean(s)
    if text_width(s, size, bold) <= max_w + _FIT_EPS:
        return s
    while s and text_width(s + "...", size, bold) > max_w + _FIT_EPS:
        s = s[:-1]
    return s.rstrip() + "..."


def _wrap(text, width_chars):
    """Wrap by character count (kept for callers that do not measure)."""
    text = str(text or "")
    width_chars = max(1, int(width_chars))
    if len(text) <= width_chars:
        return [text]
    out, cur = [], ""
    for word in text.split(" "):
        while len(word) > width_chars:
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:width_chars])
            word = word[width_chars:]
        if len(cur) + len(word) + 1 > width_chars:
            if cur:
                out.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        out.append(cur)
    return out or [""]


def _wrap_px(text, max_w, size=7.5, bold=False):
    """Word-wrap ``text`` so each line is at most ``max_w`` points wide.

    Words longer than the line are broken across lines.
    """
    words = _clean(text if text is not None else "").split()
    if not words:
        return [""]
    lines, cur = [], ""
    for word in words:
        while text_width(word, size, bold) > max_w + _FIT_EPS and len(word) > 1:
            k = 1
            while k < len(word) - 1 and \
                    text_width(word[:k + 1], size, bold) <= max_w + _FIT_EPS:
                k += 1
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(word[:k])
            word = word[k:]
        cand = f"{cur} {word}" if cur else word
        if not cur or text_width(cand, size, bold) <= max_w + _FIT_EPS:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur or not lines:
        lines.append(cur)
    return lines


def _cap_lines(lines, max_w, size, bold, max_lines):
    """Keep at most ``max_lines`` lines, ending the last one with an ellipsis."""
    if len(lines) <= max_lines:
        return lines
    lines = list(lines[:max_lines])
    lines[-1] = _fit_text(lines[-1] + " ...", max_w, size, bold)
    return lines


# ---------------------------------------------------------------------------
# BAS statements. The layout follows the QuickBAS examples (two columns, bold
# section heads, code column, rules) with OpenAusBAS branding and wording.
# ---------------------------------------------------------------------------
BAS_RIGHT_COL = 300.0      # left edge of the right-hand column
BAS_CODE_OFF = 140.0       # code (G1, 1A ...) offset from a column's left edge
BAS_AMOUNT_OFF = 168.0     # amount offset from a column's left edge
BAS_LABEL_W = 134.0        # widest label before it shrinks
BAS_COL_W = 198.0          # length of a rule under one column
BAS_ROW = 17.0             # line height of a figure row
BAS_TEXT_SIZE = 9.5
BAS_HEAD_SIZE = 11.5

# Owed and owing rows, paired by position as on the form. None = no entry.
_OWE_ROWS = [("1A", "GST on sales"), ("1C", "Wine Equalisation Tax"),
             ("1E", "Luxury Car Tax"), ("4", "PAYG Tax Withheld"),
             ("5A", "PAYG Income Tax Instalment"),
             ("6A", "Fringe Benefits Tax Instalment"),
             ("7", "Deferred Company instalment"), ("7C", "Fuel Tax Over Claim")]
_OWED_ROWS = [("1B", "GST on purchases"), ("1D", "WET Refundable"),
              ("1F", "LCT Refundable"), None,
              ("5B", "Credit from PAYG Variation"),
              ("6B", "Credit from FBT Variation"), None,
              ("7D", "Fuel Tax Credit")]


def _money(v):
    v = round(float(v or 0.0), 2)
    return f"-${abs(v):,.2f}" if v < 0 else f"${v:,.2f}"


def _abn_text(value):
    """'51 824 753 556' for an 11-digit ABN, as the examples print it."""
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) == 11:
        return f"{digits[:2]} {digits[2:5]} {digits[5:8]} {digits[8:]}"
    return str(value or "").strip() or "n/a"


def _tax_year_text(ws):
    return f"{ws.tax_year - 1} - {ws.tax_year}"


def bas_period_text(ws, quarter):
    """'Tax Year Summary 2026 - 2027' or 'Quarter 1 Jul-Sep 2026'."""
    if not quarter:
        return f"Tax Year Summary {_tax_year_text(ws)}"
    year = ws.tax_year - 1 if quarter <= 2 else ws.tax_year
    span = bas_mod.QUARTERS[quarter].split(" ", 1)[1]
    return f"Quarter {quarter} {span} {year}"


def _bas_rule(pdf, y, x1=M_LEFT, x2=PAGE_W - M_RIGHT):
    pdf.line(x1, y, x2, y, width=0.6, gray=0.45)


def _bas_section(pdf, x, y, text, size=BAS_HEAD_SIZE):
    pdf.text(x, y, text, size=size, bold=True, gray=0.2)


def _bas_item(pdf, x, y, label, code=None, value=None, bold_value=False):
    """One figure row: label, bold code and amount in fixed columns from x."""
    size = BAS_TEXT_SIZE
    if text_width(label, size) > BAS_LABEL_W:
        size = 8.5
    pdf.text(x, y, _fit_text(label, BAS_LABEL_W, size), size=size, gray=0.1)
    if code:
        pdf.text(x + BAS_CODE_OFF, y, code, size=BAS_TEXT_SIZE, bold=True, gray=0.1)
    if value is not None:
        pdf.text(x + BAS_AMOUNT_OFF, y, value, size=BAS_TEXT_SIZE,
                 bold=bold_value, gray=0.1)


def _bas_header(c, ws, title, period):
    """Title, then Business Name / ABN / Tax Year / Time Period and a rule."""
    c.pdf.text(M_LEFT, c.y, title, size=15, bold=True, gray=0.15)
    c.y += 22
    for label, value in (("Business Name", ws.business_name or ""),
                         ("ABN", _abn_text(ws.abn)),
                         ("Tax Year", _tax_year_text(ws)),
                         ("Time Period", period)):
        c.pdf.text(M_LEFT, c.y, label, size=BAS_TEXT_SIZE, gray=0.25)
        c.pdf.text(M_LEFT + BAS_CODE_OFF, c.y, value, size=BAS_TEXT_SIZE, gray=0.25)
        c.y += 15
    c.y += 3
    _bas_rule(c.pdf, c.y)
    c.y += 14


def _print_stamp(now):
    """'Monday, January 5, 2026 3:04 PM' for the footer."""
    hour = now.hour % 12 or 12
    return f"{now:%A}, {now:%B} {now.day}, {now.year} {hour}:{now:%M} {now:%p}"


def brand_footer(pdf, stamp):
    """The OpenAusBAS branding block shared by every PDF export.

    Draws, on the page that ``pdf`` is currently targeting: a rule, the app
    icon on the left and, to its right, the app name, the app name with its
    version, the print time and the project address.
    """
    rule_y = pdf.h - FOOTER_RULE
    pdf.line(M_LEFT, rule_y, pdf.w - M_RIGHT, rule_y, width=0.5, gray=0.7)
    pdf.image(M_LEFT, pdf.h - BRAND_ICON_TOP, BRAND_ICON_SIZE, BRAND_ICON_SIZE,
              brand_icon())
    lines = (
        (__app_name__, 9.5, True, 0.2),
        (f"{__app_name__} version {__version__}", 7.5, False, 0.35),
        (stamp, 7.5, False, 0.35),
        (BRAND_URL, 7.5, False, 0.35),
    )
    base = BRAND_ICON_TOP - 7.0  # distances from the bottom edge; lines step down
    for text, size, bold, gray in lines:
        pdf.text(BRAND_TEXT_X, pdf.h - base, text, size=size, bold=bold, gray=gray)
        base -= 9.5


def bas_pdf(ws, values, quarter=None, form=bas_mod.DEFAULT_FORM, gst_options=None,
            payg_set=None, path="BAS.pdf"):
    """Render a BAS statement like the QuickBAS examples.

    values: ``bas.compute`` output for the quarter (or the year when quarter is
    None). form: a key of ``bas.FORM_CODES``; it picks the optional fields.
    gst_options: GST option numbers in use (1, 2, 3). Annual exports can list
    several. payg_set: whether a quarter has a PAYG instalment option; None
    works it out from 5A.
    """
    pdf = PDF()
    c = _Cursor(pdf)
    opts = sorted({int(o) for o in (gst_options or [1]) if int(o) in (1, 2, 3)}) or [1]

    def val(key):
        return float(values.get(key, 0.0) or 0.0)

    if payg_set is None:
        payg_set = quarter is None or abs(val("5A")) >= 0.005
    has_wages = bas_mod.form_has_wages(form)
    title = f"BAS - {ws.business_name} - FY {ws.fy}"
    title += f" - {bas_mod.QUARTERS[quarter]}" if quarter else " - Annual summary"

    _bas_header(c, ws, "BUSINESS ACTIVITY STATEMENT", bas_period_text(ws, quarter))

    # ---- GST ----------------------------------------------------------------
    c.ensure(120)
    _bas_section(pdf, M_LEFT, c.y, "GST")
    c.y += 18
    labelled = quarter is not None or opts != [1]
    for opt in opts:
        if labelled:
            c.ensure(BAS_ROW)
            pdf.text(M_LEFT, c.y, bas_mod.GST_OPTION_LABELS[opt],
                     size=BAS_TEXT_SIZE, gray=0.1)
            c.y += BAS_ROW
        if opt == 1:
            for label, code in (("Total Sales", "G1"), ("Export Sales", "G2"),
                                ("Other GST-free Sales", "G3"),
                                ("Capital Purchases", "G10"),
                                ("Non-Capital Purchases", "G11")):
                if code == "G2":
                    c.ensure(BAS_ROW)
                    _bas_item(pdf, M_LEFT, c.y, "Does G1 Include GST?", None, "No")
                    c.y += BAS_ROW
                c.ensure(BAS_ROW)
                _bas_item(pdf, M_LEFT, c.y, label, code, _money(val(code)))
                c.y += BAS_ROW
        elif opt == 2:
            for note in bas_mod.GST_OPTION2_NOTES:
                for line in _wrap_px(note, PAGE_W - M_LEFT - M_RIGHT, BAS_TEXT_SIZE):
                    c.ensure(13)
                    pdf.text(M_LEFT, c.y, line, size=BAS_TEXT_SIZE, gray=0.1)
                    c.y += 13
            c.y += 4
        else:
            c.ensure(BAS_ROW * 4)
            _bas_item(pdf, M_LEFT, c.y, "GST Instalment", "G21", _money(val("G21")))
            c.y += BAS_ROW
            if val("G22"):
                _bas_item(pdf, M_LEFT, c.y, "Est. GST for year", "G22",
                          _money(val("G22")))
                c.y += BAS_ROW
            if val("G23"):
                _bas_item(pdf, M_LEFT, c.y, "Varied GST instalment", "G23",
                          _money(val("G23")))
                c.y += BAS_ROW
            if val("G24"):
                reason = dict(bas_mod.REASON_CODES).get(int(val("G24")),
                                                       str(int(val("G24"))))
                _bas_item(pdf, M_LEFT, c.y, "Reason code for variation", "G24", reason)
                c.y += BAS_ROW
    _bas_rule(pdf, c.y)
    c.y += 14

    # ---- PAYG instalments and wages -------------------------------------------
    c.ensure(150)
    _bas_section(pdf, M_LEFT, c.y, "PAYG INCOME TAX INSTALMENTS")
    if has_wages:
        _bas_section(pdf, BAS_RIGHT_COL, c.y, "WAGES AND WITHHOLDING")
    c.y += 18
    y0 = c.y
    if quarter is None:
        _bas_item(pdf, M_LEFT, y0, "Annual PAYG income tax", "5A", _money(val("5A")))
    elif payg_set:
        _bas_item(pdf, M_LEFT, y0, "PAYG Income Tax Instalment", "5A",
                  _money(val("5A")))
    else:
        pdf.text(M_LEFT, y0, "No PAYG tax instalment option set",
                 size=BAS_TEXT_SIZE, gray=0.1)
    bottom = y0
    if has_wages:
        wy = y0
        for label, code in (("Total Salary and Wages", "W1"),
                            ("Amount Withheld from W1", "W2"),
                            ("Withheld no ABN Quoted", "W4"),
                            ("Other Amounts Withheld", "W3")):
            _bas_item(pdf, BAS_RIGHT_COL, wy, label, code, _money(val(code)))
            wy += BAS_ROW
        rule_y = wy - BAS_ROW + 6
        _bas_rule(pdf, rule_y, BAS_RIGHT_COL, BAS_RIGHT_COL + BAS_COL_W)
        _bas_item(pdf, BAS_RIGHT_COL, rule_y + 14, "Total Withheld (W2+W4+W3)", "W5",
                  _money(val("W5")))
        bottom = rule_y + 14
    c.y = bottom + BAS_ROW
    _bas_rule(pdf, c.y)
    c.y += 14

    # ---- amounts owing and owed ------------------------------------------------
    c.ensure(200)
    gst_label = "GST Instalment" if 3 in opts else "GST on sales"
    _bas_section(pdf, M_LEFT, c.y, "AMOUNTS YOU OWE THE ATO")
    _bas_section(pdf, BAS_RIGHT_COL, c.y, "AMOUNTS THE ATO OWES YOU")
    c.y += 18
    for owe, owed in zip(_OWE_ROWS, _OWED_ROWS):
        left = owe if bas_mod.form_shows(form, owe[0]) else None
        right = owed if (owed and bas_mod.form_shows(form, owed[0])) else None
        if left is None and right is None:
            continue
        c.ensure(BAS_ROW)
        if left:
            code = left[0]
            label = gst_label if code == "1A" else left[1]
            _bas_item(pdf, M_LEFT, c.y, label, code,
                      _money(val(bas_mod.TOKEN_VALUE.get(code, code))))
        if right:
            code = right[0]
            _bas_item(pdf, BAS_RIGHT_COL, c.y, right[1], code,
                      _money(val(bas_mod.TOKEN_VALUE.get(code, code))))
        c.y += BAS_ROW
    c.y += 2
    _bas_rule(pdf, c.y, M_LEFT, M_LEFT + BAS_COL_W)
    _bas_rule(pdf, c.y, BAS_RIGHT_COL, BAS_RIGHT_COL + BAS_COL_W)
    c.y += 13
    _bas_item(pdf, M_LEFT, c.y, "Total", "8A", _money(val("8A")))
    _bas_item(pdf, BAS_RIGHT_COL, c.y, "Total", "8B", _money(val("8B")))
    c.y += BAS_ROW + 4
    _bas_rule(pdf, c.y)
    c.y += 14

    # ---- payment or refund --------------------------------------------------------
    c.ensure(110)
    nine = val("9")
    payable = nine > 0.005
    _bas_section(pdf, M_LEFT, c.y, "PAYMENT OR REFUND?")
    pdf.text(BAS_RIGHT_COL, c.y, "This amount is payable to the ATO" if payable
             else "This amount is refundable to you from the ATO",
             size=BAS_TEXT_SIZE, gray=0.1)
    c.y += 19
    _bas_item(pdf, M_LEFT, c.y, "Is 8A more than 8B?", None,
              "YES" if payable else "NO")
    _bas_item(pdf, BAS_RIGHT_COL, c.y, "Amount You Owe" if payable
              else "Your Refund Amount", "9", _money(abs(nine)))
    c.y += BAS_ROW + 6
    _bas_rule(pdf, c.y)
    c.y += 14

    pdf.finish(title)
    pdf.save(path)
    return path


def monthly_pdf(ws, month, values, path="BAS_monthly.pdf"):
    """Render one month's GST and PAYG withholding (not part of the quarterly BAS).

    month: the full month name, e.g. "December". values: one month from
    ``bas.monthly``.
    """
    pdf = PDF()
    c = _Cursor(pdf)

    def val(key):
        return float(values.get(key, 0.0) or 0.0)

    upper = month.upper()
    _bas_header(c, ws, "MONTHLY BAS REPORT", month)

    c.ensure(150)
    _bas_section(pdf, M_LEFT, c.y, f"GST SUMMARY FOR {upper}")
    c.y += 18
    for label, code, value in (
            ("Total Sales", "G1", _money(val("G1"))),
            ("Does G1 Include GST?", None, "No"),
            ("Export Sales", "G2", _money(val("G2"))),
            ("Other GST-free Sales", "G3", _money(val("G3"))),
            ("Capital Purchases", "G10", _money(val("G10"))),
            ("Non-Capital Purchases", "G11", _money(val("G11"))),
            ("GST on Sales", "1A", _money(val("1A"))),
            ("GST on Purchases", "1B", _money(val("1B")))):
        c.ensure(BAS_ROW)
        _bas_item(pdf, M_LEFT, c.y, label, code, value)
        c.y += BAS_ROW
    c.y += 4
    _bas_rule(pdf, c.y)
    c.y += 14

    c.ensure(150)
    _bas_section(pdf, M_LEFT, c.y, f"WAGES AND WITHHOLDING FOR {upper}")
    c.y += 18
    for label, code in (("Total Salary and Wages", "W1"),
                        ("Amount Withheld from W1", "W2"),
                        ("Withheld no ABN Quoted", "W4"),
                        ("Other Amounts Withheld", "W3")):
        c.ensure(BAS_ROW)
        _bas_item(pdf, M_LEFT, c.y, label, code, _money(val(code)))
        c.y += BAS_ROW
    c.y += 6
    _bas_rule(pdf, c.y, M_LEFT, M_LEFT + BAS_COL_W)
    c.y += 14
    _bas_item(pdf, M_LEFT, c.y, "Total Withheld (W2+W4+W3)", "W5",
              _money(val("W5")))
    c.y += BAS_ROW + 4
    _bas_rule(pdf, c.y)
    c.y += 14

    pdf.finish(f"Monthly BAS - {ws.business_name} - FY {ws.fy} - {month}")
    pdf.save(path)
    return path


# ---------------------------------------------------------------------------
# Bordered tables: transaction reports, Reports-tab tables and the calculator.
# ---------------------------------------------------------------------------
def _subtitle_lines(subtitle):
    if not subtitle:
        return []
    if isinstance(subtitle, (list, tuple)):
        return [str(s) for s in subtitle if str(s or "").strip()]
    return [line for line in str(subtitle).split("\n") if line.strip()]


def _grid_columns(headers, rows, widths, right_cols, usable):
    """Choose a body font size and column edges for a bordered table.

    Numeric columns (``right_cols``) are sized to their widest value or header
    word, so money never wraps. Text columns share the remaining width in
    proportion to ``widths``. The font shrinks from 7.5 to 6.0 pt when the
    numbers would otherwise leave too little room for the text columns.
    Returns ``(size, xs, fits)``: ``xs`` holds the n+1 column edges (points,
    relative to the left margin) and ``fits`` is False when even the smallest
    font cannot keep the numbers on one line in ``usable`` points.
    """
    n = len(headers)
    weights = []
    for i in range(n):
        w = float(widths[i]) if i < len(widths) else 1.0
        weights.append(w if w > 0 else 1.0)
    text_cols = [i for i in range(n) if i not in right_cols]
    head_words = {i: [w for w in str(headers[i]).split() if w] for i in range(n)}

    size, need, spare = _SIZES[0], {}, 0.0
    fits = True
    for size in _SIZES:
        need = {}
        for i in right_cols:
            # Bold widths: totals rows are bold and must not wrap either.
            cells = [r[i] for r in rows]
            widest = max([text_width(c, size, True) for c in cells] + [0.0])
            words = head_words[i] or [""]
            widest = max([widest] + [text_width(w, size, True) for w in words])
            need[i] = widest + 2 * _PAD_X
        spare = usable - sum(need.values())
        fits = spare >= _MIN_TEXT_COL * len(text_cols)
        if fits or size == _SIZES[-1]:
            break

    sizes = [0.0] * n
    if not fits:
        # Numbers alone do not fit: give text a fixed share and scale numbers.
        text_space = usable * 0.3 if text_cols else 0.0
        num_total = usable - text_space
        scale = num_total / sum(need.values()) if need else 1.0
        for i in right_cols:
            sizes[i] = need[i] * scale
    else:
        text_space = spare
        for i in right_cols:
            sizes[i] = need[i]
    if text_cols:
        total_w = sum(weights[i] for i in text_cols)
        for i in text_cols:
            sizes[i] = text_space * weights[i] / total_w
    xs = [0.0]
    for w in sizes:
        xs.append(xs[-1] + w)
    return size, xs, fits


def _render_grid(pdf, c, title, subtitle, headers, rows, widths, right_cols=None,
                 bold_rows=None, note=None):
    """Draw a titled, bordered table on the cursor's pages.

    The header row is shaded and repeated on every page. ``bold_rows`` are
    drawn bold on a shaded background (used for Totals and P&L subtotals).
    """
    right_cols = set(right_cols or ())
    bold_rows = set(bold_rows or ())
    m = GRID_MARGIN
    usable = pdf.w - 2 * m
    n = len(headers)
    headers = ["" if h is None else str(h) for h in headers]
    body = []
    for row in rows:
        vals = ["" if v is None else str(v) for v in row][:n]
        body.append(vals + [""] * (n - len(vals)))

    pdf.text(m, c.y, title, size=14, bold=True, gray=0.08)
    c.y += 18
    for line in _subtitle_lines(subtitle):
        pdf.text(m, c.y, line, size=9, gray=0.3)
        c.y += 12
    c.y += 8

    size, xs, _fits = _grid_columns(headers, body, widths, right_cols, usable)
    line_h = size * 1.3
    cap = size * 0.72
    limit = pdf.h - M_BOTTOM
    col_w = [xs[i + 1] - xs[i] - 2 * _PAD_X for i in range(n)]

    def wrap_cells(values, bold, max_lines):
        return [_cap_lines(_wrap_px(v, col_w[i], size, bold), col_w[i], size, bold, max_lines)
                for i, v in enumerate(values)]

    def row_height(cells):
        return 2 * _PAD_Y + max(len(lines) for lines in cells) * line_h

    def draw(cells, top, height, bold, fill):
        for i, lines in enumerate(cells):
            x0, x1 = m + xs[i], m + xs[i + 1]
            pdf.rect(x0, top, x1 - x0, height, fill_gray=fill,
                     stroke_gray=_CELL_GRAY, line_width=0.4)
            for j, ln in enumerate(lines):
                baseline = top + _PAD_Y + j * line_h + (line_h + cap) / 2
                if i in right_cols:
                    pdf.text_right(x1 - _PAD_X, baseline, ln, size=size, bold=bold, gray=0.1)
                else:
                    pdf.text(x0 + _PAD_X, baseline, ln, size=size, bold=bold, gray=0.1)

    head_cells = wrap_cells(headers, True, 3)
    head_h = row_height(head_cells)
    if c.y + head_h + line_h + 2 * _PAD_Y > limit:
        c.new_page()
    draw(head_cells, c.y, head_h, True, _HEAD_FILL)
    c.y += head_h

    for idx, row in enumerate(body):
        is_bold = idx in bold_rows
        cells = wrap_cells(row, is_bold, 4)
        h = row_height(cells)
        if c.y + h > limit:
            c.new_page()
            draw(head_cells, c.y, head_h, True, _HEAD_FILL)
            c.y += head_h
        draw(cells, c.y, h, is_bold, _TOTAL_FILL if is_bold else None)
        c.y += h

    if note:
        c.y += 10
        for para in _wrap_px(note, usable, 7.5):
            if c.y + 10 > limit:
                c.new_page()
            pdf.text(m, c.y, para, size=7.5, gray=0.45)
            c.y += 10


def _table_page_size(headers, rows, widths, right_cols):
    """A4 portrait, or A4 landscape when the numbers cannot fit portrait.

    Wide summaries (e.g. the monthly P&L with 13 money columns) switch to
    landscape so every figure stays on one line; transaction tables stay portrait.
    """
    body = [["" if v is None else str(v) for v in row] for row in rows]
    usable = PAGE_W - 2 * GRID_MARGIN
    _size, _xs, fits = _grid_columns([str(h) for h in headers], body, widths,
                                     set(right_cols or ()), usable)
    return (PAGE_W, PAGE_H) if fits else (PAGE_H, PAGE_W)


def table_pdf(title, subtitle, headers, rows, path, widths, right_cols=None, note=None,
              bold_rows=None):
    """Render a generic bordered table PDF.

    headers: list of str, rows: list of lists, widths: relative weights for the
    text columns. right_cols: indices of numeric columns (right-aligned, never
    wrapped). bold_rows: indices of rows drawn bold on a shaded background.
    """
    pdf = PDF(*_table_page_size(headers, rows, widths, right_cols))
    c = _Cursor(pdf)
    _render_grid(pdf, c, title, subtitle, headers, rows, widths,
                 right_cols=right_cols, bold_rows=bold_rows, note=note)
    pdf.finish(title)
    pdf.save(path)
    return path


def detail_pdf(title, subtitle, headers, rows, path, widths,
               right_cols=None, bold_rows=None, note=None):
    """Render a detailed transaction report PDF (bordered grid, repeating header)."""
    return table_pdf(title, subtitle, headers, rows, path, widths,
                     right_cols=right_cols, note=note, bold_rows=bold_rows)
