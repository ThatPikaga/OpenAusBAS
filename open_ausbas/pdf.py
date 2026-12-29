"""Minimal dependency-free PDF writer (PDF 1.4, Helvetica).

Used for BAS summaries and transaction/report tables so PDF export works from
both the CLI and the GUI without Qt or third-party packages.

Text is measured with the standard Helvetica and Helvetica-Bold AFM widths, so
wrapping, right alignment and column sizing match what the viewer draws.
"""
import zlib
from datetime import datetime

from . import __app_name__, __version__, abn
from . import bas as bas_mod
from . import rules as rules_mod

PAGE_W, PAGE_H = 595.0, 842.0  # A4 points
M_LEFT, M_RIGHT, M_TOP, M_BOTTOM = 42.0, 42.0, 48.0, 46.0
GRID_MARGIN = 36.0             # side margin for bordered tables
FOOTER_BASELINE = 26.0         # distance from the bottom edge to the footer text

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


class PDF:
    def __init__(self, width=PAGE_W, height=PAGE_H):
        self.w = float(width)
        self.h = float(height)
        self.pages = []
        self.title = ""
        self.subject = ""
        self.compress = True

    def new_page(self):
        self.pages.append([])
        return len(self.pages) - 1

    def _op(self, s):
        if not self.pages:
            self.new_page()
        self.pages[-1].append(s.encode("latin-1", "replace"))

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
        """Add the footer (title on the left, ``Page N of M`` on the right)."""
        self.title = title
        n = len(self.pages)
        y = self.h - FOOTER_BASELINE
        for i, ops in enumerate(self.pages):
            label = f"Page {i + 1} of {n}"
            label_w = text_width(label, 7.5)
            room = self.w - M_LEFT - M_RIGHT - label_w - 12
            shown = _fit_text(title, room, 7.0)
            ops.append((f"BT /F1 7 Tf 0.45 g 1 0 0 1 {M_LEFT:.2f} {y:.2f} Tm "
                        f"({_esc(shown)}) Tj ET").encode("latin-1", "replace"))
            x = self.w - M_RIGHT - label_w
            ops.append((f"BT /F1 7.5 Tf 0.45 g 1 0 0 1 {x:.2f} {y:.2f} Tm "
                        f"({_esc(label)}) Tj ET").encode("latin-1", "replace"))

    def save(self, path):
        if not self.pages:
            self.new_page()
        n = len(self.pages)
        f1, f2 = 3 + 2 * n, 4 + 2 * n
        objs = {}
        kids = []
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
                         f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> "
                         f"/Contents {cid} 0 R >>").encode()
        objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objs[2] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] "
                   f"/Count {n} >>").encode()
        objs[f1] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        objs[f2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        info_num = 5 + 2 * n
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


def bas_pdf(ws, values, quarter=None, opts=None, super_est=None, path="BAS.pdf", note=None):
    """Render a BAS summary PDF."""
    pdf = PDF()
    c = _Cursor(pdf)
    title = f"BAS - {ws.business_name} - FY {ws.fy}"
    if quarter:
        title += f" - {bas_mod.QUARTERS[quarter]}"
    else:
        title += " - Annual summary"
    usable = PAGE_W - M_LEFT - M_RIGHT

    c.pdf.text(M_LEFT, c.y, title, size=15, bold=True)
    c.y += 20
    c.pdf.text(M_LEFT, c.y, f"ABN: {ws.abn or 'n/a'}", size=9.5, gray=0.25)
    if opts:
        opt = ", ".join(f"{k}: {v:g}" for k, v in sorted(opts.items()))
        c.pdf.text_right(PAGE_W - M_RIGHT, c.y, f"Options: {opt}", size=9, gray=0.35)
    c.y += 16
    c.pdf.line(M_LEFT, c.y, PAGE_W - M_RIGHT, c.y)
    c.y += 16

    groups = [
        ("GST", ["G1", "G2", "G3", "1A", "1B", "G10", "G11"]),
        ("PAYG and wages", ["W1", "W2", "W3", "W4", "W5"]),
        ("Other", ["5A", "5B", "6A", "6B", "7", "1C", "1D", "1E", "1F", "7C", "7D"]),
        ("Totals", ["8A", "8B", "9"]),
    ]
    x_val = PAGE_W - M_RIGHT - 6
    for gname, keys in groups:
        c.ensure(30)
        c.pdf.text(M_LEFT, c.y, gname.upper(), size=9, bold=True, gray=0.35)
        c.y += 13
        for k in keys:
            v = float(values.get(k, 0.0))
            if abs(v) < 1e-9 and k not in ("8A", "8B", "9"):
                continue
            c.ensure(16)
            label = bas_mod.BAS_LABELS[k]
            c.pdf.text(M_LEFT + 6, c.y, label, size=10)
            c.pdf.text_right(x_val, c.y, f"${v:,.2f}", size=10, bold=(k == "9"))
            c.pdf.line(M_LEFT, c.y + 5, PAGE_W - M_RIGHT, c.y + 5, width=0.25, gray=0.85)
            c.y += 16
        c.y += 8

    if super_est:
        c.ensure(24)
        c.pdf.text(M_LEFT, c.y, f"Superannuation estimate @ {super_est[1] * 100:.1f}%: "
                               f"${super_est[0]:,.2f}", size=9.5, gray=0.25)
        c.y += 18

    status = "valid" if abn.valid_abn(ws.abn) else "INVALID - check digits"
    c.ensure(12)
    c.pdf.text(M_LEFT, c.y, f"ABN checksum: {status}", size=8, gray=0.4)
    c.y += 11

    try:
        checked = rules_mod.load().get("checked_on", "unknown")
    except Exception:
        checked = "unknown"
    c.ensure(12)
    c.pdf.text(M_LEFT, c.y, f"Rules checked on: {checked}", size=8, gray=0.45)
    c.y += 20

    c.ensure(18)
    c.pdf.text(M_LEFT, c.y, "RECONCILIATION", size=9, bold=True, gray=0.35)
    c.y += 13
    taxable = (float(values.get("G1", 0.0)) - float(values.get("G2", 0.0))
               - float(values.get("G3", 0.0)))
    purchases = float(values.get("G10", 0.0)) + float(values.get("G11", 0.0))
    for label, amount in [
        ("Taxable sales (G1 - G2 - G3)", taxable),
        ("Total purchases (G10 + G11)", purchases),
    ]:
        c.ensure(16)
        c.pdf.text(M_LEFT + 6, c.y, label, size=10)
        c.pdf.text_right(PAGE_W - M_RIGHT - 6, c.y, f"${amount:,.2f}", size=10)
        c.pdf.line(M_LEFT, c.y + 5, PAGE_W - M_RIGHT, c.y + 5, width=0.25, gray=0.85)
        c.y += 16

    c.y += 10
    for para in _wrap_px(note or (
            "Generated from your own .qbs data and the rate table in rules.json. "
            "This app does not lodge anything. Check every figure against the ATO or "
            "your accountant before submitting a BAS. Not financial advice."), usable, 8):
        c.ensure(12)
        c.pdf.text(M_LEFT, c.y, para, size=8, gray=0.45)
        c.y += 11

    pdf.finish(title)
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
