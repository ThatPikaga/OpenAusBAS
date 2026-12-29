"""Minimal dependency-free PDF writer (PDF 1.4, Helvetica).

Used for BAS summaries and transaction reports so PDF export works from both
the CLI and the GUI without Qt or third-party packages.
"""
import zlib
from datetime import datetime

from . import __app_name__, __version__, abn
from . import bas as bas_mod
from . import rules as rules_mod

PAGE_W, PAGE_H = 595.0, 842.0  # A4 points
M_LEFT, M_RIGHT, M_TOP, M_BOTTOM = 42.0, 42.0, 48.0, 46.0


_WINANSI = {
    "\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"', "\u2022": "*", "\u2713": "v",
    "\u2717": "x", "\u2192": "->", "\u2264": "<=", "\u2265": ">=",
    "\u00d7": "x", "\u00f7": "/", "\u2026": "...",
}


def _esc(s):
    s = str(s)
    for k, v in _WINANSI.items():
        s = s.replace(k, v)
    s = s.replace("\r", " ").replace("\n", " ")
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == "(":
            out.append("\\(")
        elif ch == ")":
            out.append("\\)")
        elif ord(ch) > 255 or ord(ch) < 32:
            out.append("?")
        else:
            out.append(ch)
    return "".join(out)


class PDF:
    def __init__(self):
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
        font = "F2" if bold else "F1"
        y = PAGE_H - y_top
        self._op(f"BT /{font} {size:.1f} Tf {gray:.3f} g 1 0 0 1 {x:.2f} {y:.2f} Tm "
                 f"({_esc(s)}) Tj ET")

    def text_right(self, x_right, y_top, s, size=10.0, bold=False, gray=0.0):
        # approximate right alignment using Helvetica character widths
        s = str(s)
        width = 0.0
        for c in s:
            if c == " ":
                width += 0.278
            elif c in ".,'":
                width += 0.278
            elif c in "()-$":
                width += 0.333
            elif c.isdigit():
                width += 0.556
            elif c.isupper():
                width += 0.667
            else:
                width += 0.5
        self.text(x_right - width * size, y_top, s, size=size, bold=bold, gray=gray)

    def line(self, x1, y1_top, x2, y2_top, width=0.5, gray=0.55):
        self._op(f"{gray:.3f} G {width:.2f} w {x1:.2f} {PAGE_H - y1_top:.2f} m "
                 f"{x2:.2f} {PAGE_H - y2_top:.2f} l S")

    def finish(self, title):
        self.title = title
        n = len(self.pages)
        for i, ops in enumerate(self.pages):
            y = PAGE_H - 24
            ops.append((f"BT /F1 7.5 Tf 0.5 g 1 0 0 1 {M_LEFT:.2f} {y:.2f} Tm "
                        f"({_esc(title)}) Tj ET").encode("latin-1", "replace"))
            ops.append((f"BT /F1 7.5 Tf 0.5 g 1 0 0 1 "
                        f"{PAGE_W - M_RIGHT - 48:.2f} {y:.2f} Tm "
                        f"(Page {i + 1} of {n}) Tj ET").encode("latin-1", "replace"))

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
            objs[pid] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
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
        if self.y + h > PAGE_H - M_BOTTOM:
            self.new_page()


def _wrap(text, width_chars):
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


def bas_pdf(ws, values, quarter=None, opts=None, super_est=None, path="BAS.pdf", note=None):
    """Render a BAS summary PDF."""
    pdf = PDF()
    c = _Cursor(pdf)
    title = f"BAS - {ws.business_name} - FY {ws.fy}"
    if quarter:
        title += f" - {bas_mod.QUARTERS[quarter]}"
    else:
        title += " - Annual summary"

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
        c.y += 6

    if super_est:
        c.ensure(24)
        c.pdf.text(M_LEFT, c.y, f"Superannuation estimate @ {super_est[1] * 100:.1f}%: "
                               f"${super_est[0]:,.2f}", size=9.5, gray=0.25)
        c.y += 16

    status = "valid" if abn.valid_abn(ws.abn) else "INVALID - check digits"
    c.ensure(12)
    c.pdf.text(M_LEFT, c.y, f"ABN checksum: {status}", size=8, gray=0.4)
    c.y += 10

    try:
        checked = rules_mod.load().get("checked_on", "unknown")
    except Exception:
        checked = "unknown"
    c.ensure(12)
    c.pdf.text(M_LEFT, c.y, f"Rules checked on: {checked}", size=8, gray=0.45)
    c.y += 12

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
        c.y += 16

    c.y += 8
    for para in _wrap(note or (
            "Generated from your own .qbs data and the rate table in rules.json. "
            "This app does not lodge anything. Check every figure against the ATO or "
            "your accountant before submitting a BAS. Not financial advice."), 105):
        c.ensure(12)
        c.pdf.text(M_LEFT, c.y, para, size=8, gray=0.45)
        c.y += 11

    pdf.finish(title)
    pdf.save(path)
    return path


def table_pdf(title, subtitle, headers, rows, path, widths, right_cols=None, note=None):
    """Render a generic transaction/report table PDF.

    headers: list of str, rows: list of lists, widths: relative column widths.
    right_cols: set of column indices to right-align.
    """
    right_cols = right_cols or set()
    m = 36.0
    usable = PAGE_W - m * 2
    total_w = float(sum(widths))
    xs = [m]
    for w in widths:
        xs.append(xs[-1] + usable * w / total_w)
    pdf = PDF()
    c = _Cursor(pdf)
    c.pdf.text(m, c.y, title, size=14, bold=True)
    c.y += 17
    if subtitle:
        c.pdf.text(m, c.y, subtitle, size=9, gray=0.3)
        c.y += 14
    c.y += 4
    c.pdf.line(m, c.y, PAGE_W - m, c.y)
    c.y += 12

    def draw_head():
        maxlines = 1
        cells = []
        for i, h in enumerate(headers):
            chars = max(4, int((xs[i + 1] - xs[i] - 4) / 3.2))
            lines = _wrap(h, chars)
            cells.append(lines)
            maxlines = max(maxlines, len(lines))
        for i, lines in enumerate(cells):
            for j, ln in enumerate(lines):
                yy = c.y + j * 8
                if i in right_cols:
                    c.pdf.text_right(xs[i + 1] - 4, yy, ln, size=7.5, bold=True, gray=0.2)
                else:
                    c.pdf.text(xs[i] + 2, yy, ln, size=7.5, bold=True, gray=0.2)
        c.y += (maxlines - 1) * 8 + 7
        c.pdf.line(m, c.y, PAGE_W - m, c.y, width=0.35, gray=0.7)
        c.y += 10
        return (maxlines - 1) * 8 + 17

    head_h = draw_head()
    for row in rows:
        cells = ["" if v is None else str(v) for v in row]
        wrapped = []
        maxlines = 1
        for i, cell in enumerate(cells):
            chars = max(4, int((xs[i + 1] - xs[i] - 4) / 3.2))
            lines = _wrap(cell, chars)
            if len(lines) > 3:
                lines = lines[:3]
                lines[-1] = lines[-1][:max(0, chars - 3)] + "..."
            wrapped.append(lines)
            maxlines = max(maxlines, len(lines))
        rowh = 10 + (maxlines - 1) * 8
        if c.y + rowh + head_h > PAGE_H - M_BOTTOM:
            c.new_page()
            draw_head()
        for i, lines in enumerate(wrapped):
            for j, ln in enumerate(lines):
                yy = c.y + j * 8
                if i in right_cols:
                    c.pdf.text_right(xs[i + 1] - 4, yy, ln, size=7.5)
                else:
                    c.pdf.text(xs[i] + 2, yy, ln, size=7.5)
        c.y += rowh
        c.pdf.line(m, c.y - 4, PAGE_W - m, c.y - 4, width=0.2, gray=0.88)

    if note:
        c.y += 10
        for para in _wrap(note, 118):
            c.ensure(11)
            c.pdf.text(m, c.y, para, size=7.5, gray=0.45)
            c.y += 10

    pdf.finish(title)
    pdf.save(path)
    return path
