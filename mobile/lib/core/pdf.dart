/// Minimal dependency-free PDF writer (PDF 1.4, Helvetica), ported from the
/// desktop OpenAusBAS `pdf.py`.
///
/// BAS summaries, records lists and report tables export as real PDF bytes on
/// Android and in the browser without any platform plugin or network
/// dependency. Text is measured with the standard Helvetica and Helvetica-Bold
/// AFM widths, so right alignment, column sizing and wrapping match what a
/// viewer draws.
library;

import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'app_version.dart';
import 'bas.dart' as bas;
import 'money.dart';
import 'reports.dart';
import 'rules.dart';

const double _pageW = 595.0; // A4 portrait, points
const double _pageH = 842.0;
const double _landscapeW = _pageH;
const double _landscapeH = _pageW;
const double _mLeft = 42.0;
const double _mRight = 42.0;
const double _mTop = 48.0;
const double _mBottom = 46.0;
const double _gridMargin = 36.0; // side margin for bordered tables
const double _footerBaseline = 26.0; // from the bottom edge to the footer text

const Map<String, String> _winAnsi = {
  '\u2013': '-',
  '\u2014': '-',
  '\u2018': "'",
  '\u2019': "'",
  '\u201c': '"',
  '\u201d': '"',
  '\u2022': '*',
  '\u2713': 'v',
  '\u2717': 'x',
  '\u2192': '->',
  '\u2264': '<=',
  '\u2265': '>=',
  '\u00d7': 'x',
  '\u00f7': '/',
  '\u2026': '...',
  '\u00a0': ' ',
};

// Helvetica / Helvetica-Bold advance widths for ASCII 32..126 (1/1000 em).
const List<int> _helv = [
  278,
  278,
  355,
  556,
  556,
  889,
  667,
  191,
  333,
  333,
  389,
  584,
  278,
  333,
  278,
  278,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  278,
  278,
  584,
  584,
  584,
  556,
  1015,
  667,
  667,
  722,
  722,
  667,
  611,
  778,
  722,
  278,
  500,
  667,
  556,
  833,
  722,
  778,
  667,
  778,
  722,
  667,
  611,
  722,
  667,
  944,
  667,
  667,
  611,
  278,
  278,
  278,
  469,
  556,
  333,
  556,
  556,
  500,
  556,
  556,
  278,
  556,
  556,
  222,
  222,
  500,
  222,
  833,
  556,
  556,
  556,
  556,
  333,
  500,
  278,
  556,
  500,
  722,
  500,
  500,
  500,
  334,
  260,
  334,
  584,
];
const List<int> _helvBold = [
  278,
  333,
  474,
  556,
  556,
  889,
  722,
  238,
  333,
  333,
  389,
  584,
  278,
  333,
  278,
  278,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  556,
  333,
  333,
  584,
  584,
  584,
  611,
  975,
  722,
  722,
  722,
  722,
  667,
  611,
  778,
  722,
  278,
  556,
  722,
  611,
  833,
  722,
  778,
  667,
  778,
  722,
  667,
  611,
  722,
  667,
  944,
  667,
  667,
  611,
  333,
  278,
  333,
  584,
  556,
  333,
  556,
  611,
  556,
  611,
  556,
  333,
  611,
  611,
  278,
  278,
  556,
  278,
  889,
  611,
  611,
  611,
  611,
  389,
  556,
  333,
  611,
  556,
  778,
  556,
  556,
  500,
  389,
  280,
  389,
  584,
];
const int _unknownW = 556;

// Cell styling for bordered tables.
const double _padX = 3.0;
const double _padY = 3.0;
const double _cellGray = 0.5;
const double _headFill = 0.88;
const double _totalFill = 0.94;
const List<double> _sizes = [7.5, 7.0, 6.5, 6.0]; // body sizes, largest first
const double _minTextCol = 55.0; // points kept per text column when shrinking
const double _fitEps = 0.05; // float tolerance when fitting text

/// Maps text to the Latin-1 subset the built-in fonts can draw, on one line.
String _clean(Object? value) {
  var s = value?.toString() ?? '';
  _winAnsi.forEach((key, replacement) {
    s = s.replaceAll(key, replacement);
  });
  s = s.replaceAll('\t', ' ').replaceAll('\r', ' ').replaceAll('\n', ' ');
  final out = StringBuffer();
  for (final rune in s.runes) {
    out.writeCharCode(rune > 255 || rune < 32 ? 0x3f : rune);
  }
  return out.toString();
}

String _esc(String cleaned) => cleaned
    .replaceAll(r'\', r'\\')
    .replaceAll('(', r'\(')
    .replaceAll(')', r'\)');

/// Advance width of [text] in points, using Helvetica metrics.
double textWidth(String text, {double size = 10, bool bold = false}) {
  final table = bold ? _helvBold : _helv;
  var total = 0;
  for (final unit in _clean(text).codeUnits) {
    total += unit >= 32 && unit <= 126 ? table[unit - 32] : _unknownW;
  }
  return total * size / 1000;
}

/// Shortens [text] with an ellipsis so it fits within [maxW] points.
String _fitText(String text, double maxW, double size, {bool bold = false}) {
  var s = _clean(text);
  if (textWidth(s, size: size, bold: bold) <= maxW + _fitEps) return s;
  while (s.isNotEmpty &&
      textWidth('$s...', size: size, bold: bold) > maxW + _fitEps) {
    s = s.substring(0, s.length - 1);
  }
  return '${s.trimRight()}...';
}

/// Word-wraps [text] so each line is at most [maxW] points wide. Words that
/// are longer than a line are broken across lines.
List<String> _wrapPx(
  String text,
  double maxW, {
  double size = 7.5,
  bool bold = false,
}) {
  final words = _clean(text)
      .split(RegExp(r'\s+'))
      .where((w) => w.isNotEmpty)
      .toList();
  if (words.isEmpty) return [''];
  final lines = <String>[];
  var cur = '';
  for (var word in words) {
    while (textWidth(word, size: size, bold: bold) > maxW + _fitEps &&
        word.length > 1) {
      var k = 1;
      while (k < word.length - 1 &&
          textWidth(word.substring(0, k + 1), size: size, bold: bold) <=
              maxW + _fitEps) {
        k++;
      }
      if (cur.isNotEmpty) {
        lines.add(cur);
        cur = '';
      }
      lines.add(word.substring(0, k));
      word = word.substring(k);
    }
    final candidate = cur.isNotEmpty ? '$cur $word' : word;
    if (cur.isEmpty ||
        textWidth(candidate, size: size, bold: bold) <= maxW + _fitEps) {
      cur = candidate;
    } else {
      lines.add(cur);
      cur = word;
    }
  }
  if (cur.isNotEmpty || lines.isEmpty) lines.add(cur);
  return lines;
}

/// Keeps at most [maxLines] lines, ending the last one with an ellipsis.
List<String> _capLines(
  List<String> lines,
  double maxW,
  double size,
  bool bold,
  int maxLines,
) {
  if (lines.length <= maxLines) return lines;
  final kept = lines.sublist(0, maxLines);
  kept[maxLines - 1] = _fitText(
    '${kept[maxLines - 1]} ...',
    maxW,
    size,
    bold: bold,
  );
  return kept;
}

String _pdfDate() {
  final now = DateTime.now().toUtc();
  String two(int v) => v.toString().padLeft(2, '0');
  return 'D:${now.year}${two(now.month)}${two(now.day)}'
      '${two(now.hour)}${two(now.minute)}${two(now.second)}Z';
}

String _textOp(
  double x,
  double yPdf,
  String text, {
  double size = 10,
  bool bold = false,
  double gray = 0,
}) {
  final font = bold ? 'F2' : 'F1';
  return 'BT /$font ${size.toStringAsFixed(1)} Tf '
      '${gray.toStringAsFixed(3)} g 1 0 0 1 '
      '${x.toStringAsFixed(2)} ${yPdf.toStringAsFixed(2)} Tm '
      '(${_esc(_clean(text))}) Tj ET';
}

class _Pdf {
  _Pdf({this.pageWidth = _pageW, this.pageHeight = _pageH});

  final double pageWidth;
  final double pageHeight;
  final List<List<String>> pages = [];
  String title = '';

  void newPage() => pages.add([]);

  void _add(String op) {
    if (pages.isEmpty) newPage();
    pages.last.add(op);
  }

  /// Draws text with its baseline [yTop] points below the top edge.
  void text(
    double x,
    double yTop,
    String s, {
    double size = 10,
    bool bold = false,
    double gray = 0,
  }) {
    _add(_textOp(x, pageHeight - yTop, s, size: size, bold: bold, gray: gray));
  }

  void textRight(
    double xRight,
    double yTop,
    String s, {
    double size = 10,
    bool bold = false,
    double gray = 0,
  }) {
    text(
      xRight - textWidth(s, size: size, bold: bold),
      yTop,
      s,
      size: size,
      bold: bold,
      gray: gray,
    );
  }

  void line(
    double x1,
    double y1Top,
    double x2,
    double y2Top, {
    double lineWidth = 0.5,
    double gray = 0.55,
  }) {
    _add(
      '${gray.toStringAsFixed(3)} G ${lineWidth.toStringAsFixed(2)} w '
      '${x1.toStringAsFixed(2)} ${(pageHeight - y1Top).toStringAsFixed(2)} m '
      '${x2.toStringAsFixed(2)} ${(pageHeight - y2Top).toStringAsFixed(2)} l S',
    );
  }

  /// Draws a rectangle, filled and/or stroked, with its top edge at [yTop].
  void rect(
    double x,
    double yTop,
    double w,
    double h, {
    double? fillGray,
    double? strokeGray,
    double lineWidth = 0.5,
  }) {
    final ops = <String>[];
    if (fillGray != null) ops.add('${fillGray.toStringAsFixed(3)} g');
    if (strokeGray != null) {
      ops.add(
        '${strokeGray.toStringAsFixed(3)} G ${lineWidth.toStringAsFixed(2)} w',
      );
    }
    final y = pageHeight - yTop - h;
    ops.add(
      '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} '
      '${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re',
    );
    if (fillGray != null && strokeGray != null) {
      ops.add('B');
    } else if (fillGray != null) {
      ops.add('f');
    } else {
      ops.add('S');
    }
    _add(ops.join(' '));
  }

  /// Adds the footer to every page: the title on the left (shortened to fit)
  /// and `Page N of M` on the right.
  void finish(String documentTitle) {
    title = documentTitle;
    final n = pages.length;
    for (var i = 0; i < n; i++) {
      final label = 'Page ${i + 1} of $n';
      final labelW = textWidth(label, size: 7.5);
      final room = pageWidth - _mLeft - _mRight - labelW - 12;
      final shown = _fitText(documentTitle, room, 7.0);
      pages[i]
        ..add(_textOp(_mLeft, _footerBaseline, shown, size: 7, gray: 0.45))
        ..add(
          _textOp(
            pageWidth - _mRight - labelW,
            _footerBaseline,
            label,
            size: 7.5,
            gray: 0.45,
          ),
        );
    }
  }

  Uint8List build() {
    if (pages.isEmpty) newPage();
    final n = pages.length;
    final f1 = 3 + 2 * n;
    final f2 = 4 + 2 * n;
    final infoNum = 5 + 2 * n;
    final objs = <int, List<int>>{};
    final kids = <int>[];

    List<int> bytes(String text) => latin1.encode(text);

    for (var i = 0; i < n; i++) {
      final pid = 3 + 2 * i;
      final cid = 4 + 2 * i;
      kids.add(pid);
      final content = latin1.encode(pages[i].join('\n'));
      objs[cid] = <int>[
        ...bytes('<< /Length ${content.length} >>\nstream\n'),
        ...content,
        ...bytes('\nendstream'),
      ];
      objs[pid] = bytes(
        '<< /Type /Page /Parent 2 0 R '
        '/MediaBox [0 0 ${pageWidth.toStringAsFixed(0)} ${pageHeight.toStringAsFixed(0)}] '
        '/Resources << /Font << /F1 $f1 0 R /F2 $f2 0 R >> >> '
        '/Contents $cid 0 R >>',
      );
    }
    objs[1] = bytes('<< /Type /Catalog /Pages 2 0 R >>');
    objs[2] = bytes(
      '<< /Type /Pages /Kids [${kids.map((k) => '$k 0 R').join(' ')}] '
      '/Count $n >>',
    );
    objs[f1] = bytes(
      '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica '
      '/Encoding /WinAnsiEncoding >>',
    );
    objs[f2] = bytes(
      '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold '
      '/Encoding /WinAnsiEncoding >>',
    );
    objs[infoNum] = latin1.encode(
      '<< /Title (${_esc(_clean(title))}) /Author (OpenAusBAS) '
      '/Creator ($basAppName ${appVersionText()}) /CreationDate (${_pdfDate()}) >>',
    );

    final out = <int>[];
    void writeText(String text) => out.addAll(latin1.encode(text));
    void writeBytes(List<int> data) => out.addAll(data);

    out.addAll(<int>[0x25, 0x50, 0x44, 0x46, 0x2d, 0x31, 0x2e, 0x34, 0x0a]);
    out.addAll(<int>[0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]);
    final offsets = <int, int>{};
    final sorted = objs.keys.toList()..sort();
    for (final num in sorted) {
      offsets[num] = out.length;
      writeText('$num 0 obj\n');
      writeBytes(objs[num]!);
      writeText('\nendobj\n');
    }
    final xrefPos = out.length;
    final maxNum = sorted.last;
    writeText('xref\n0 ${maxNum + 1}\n');
    writeText('0000000000 65535 f \n');
    for (var num = 1; num <= maxNum; num++) {
      final offset = offsets[num];
      if (offset != null) {
        writeText('${offset.toString().padLeft(10, '0')} 00000 n \n');
      } else {
        writeText('0000000000 65535 f \n');
      }
    }
    writeText(
      'trailer\n<< /Size ${maxNum + 1} /Root 1 0 R /Info $infoNum 0 R >>\n'
      'startxref\n$xrefPos\n%%EOF\n',
    );
    return Uint8List.fromList(out);
  }
}

class _Cursor {
  _Cursor(this.pdf) {
    pdf.newPage();
  }

  final _Pdf pdf;
  double y = _mTop;

  void newPage() {
    pdf.newPage();
    y = _mTop;
  }

  void ensure(double height) {
    if (y + height > pdf.pageHeight - _mBottom) newPage();
  }
}

// ---------------------------------------------------------------------------
// Bordered tables: Records lists, Reports tables and BAS-style grids.
// ---------------------------------------------------------------------------

class _GridColumns {
  const _GridColumns(this.size, this.xs, this.fits);

  /// Body font size.
  final double size;

  /// n+1 column edges, relative to the left margin.
  final List<double> xs;

  /// False when even the smallest font cannot keep numbers on one line.
  final bool fits;
}

/// Chooses a body font size and column edges for a bordered table.
///
/// Numeric columns ([rightCols]) are sized to their widest value or header
/// word so money never wraps. Text columns share the remaining width in
/// proportion to [widths]. The font shrinks from 7.5 to 6.0 pt when the numbers
/// would leave too little room for the text columns.
_GridColumns _gridColumns(
  List<String> headers,
  List<List<String>> rows,
  List<double> widths,
  Set<int> rightCols,
  double usable,
) {
  final n = headers.length;
  final weights = [
    for (var i = 0; i < n; i++)
      i < widths.length && widths[i] > 0 ? widths[i] : 1.0,
  ];
  final textCols = [
    for (var i = 0; i < n; i++)
      if (!rightCols.contains(i)) i,
  ];
  final headWords = [
    for (final h in headers)
      h.split(RegExp(r'\s+')).where((w) => w.isNotEmpty).toList(),
  ];

  var size = _sizes.first;
  var need = <int, double>{};
  var spare = 0.0;
  var fits = true;
  for (final candidate in _sizes) {
    size = candidate;
    need = {};
    for (final i in rightCols) {
      // Bold widths: totals rows are bold and must not wrap either.
      var widest = 0.0;
      for (final row in rows) {
        widest = math.max(widest, textWidth(row[i], size: size, bold: true));
      }
      for (final word in headWords[i].isEmpty ? [''] : headWords[i]) {
        widest = math.max(widest, textWidth(word, size: size, bold: true));
      }
      need[i] = widest + 2 * _padX;
    }
    spare = usable - need.values.fold(0.0, (sum, w) => sum + w);
    fits = spare >= _minTextCol * textCols.length;
    if (fits) break;
  }

  final sizes = List<double>.filled(n, 0);
  double textSpace;
  if (!fits) {
    // Numbers alone do not fit: give text a fixed share and scale the numbers.
    textSpace = textCols.isNotEmpty ? usable * 0.3 : 0.0;
    final numTotal = usable - textSpace;
    final needSum = need.values.fold(0.0, (sum, w) => sum + w);
    final scale = need.isEmpty || needSum == 0 ? 1.0 : numTotal / needSum;
    for (final i in rightCols) {
      sizes[i] = need[i]! * scale;
    }
  } else {
    textSpace = spare;
    for (final i in rightCols) {
      sizes[i] = need[i]!;
    }
  }
  if (textCols.isNotEmpty) {
    final totalW = textCols.fold(0.0, (sum, i) => sum + weights[i]);
    for (final i in textCols) {
      sizes[i] = textSpace * weights[i] / totalW;
    }
  }
  final xs = <double>[0.0];
  for (final w in sizes) {
    xs.add(xs.last + w);
  }
  return _GridColumns(size, xs, fits);
}

List<List<String>> _normalisedRows(int columns, List<List<String>> rows) => [
  for (final row in rows)
    [for (var i = 0; i < columns; i++) i < row.length ? row[i] : ''],
];

/// A4 portrait, or A4 landscape when the numbers cannot fit portrait.
/// Wide summaries (the monthly report) switch to landscape only when even the
/// smallest font cannot keep every figure on one line.
({double width, double height}) _tablePageSize(
  List<String> headers,
  List<List<String>> rows,
  List<double> widths,
  Set<int> rightCols,
) {
  final body = _normalisedRows(headers.length, rows);
  final usable = _pageW - 2 * _gridMargin;
  final grid = _gridColumns(headers, body, widths, rightCols, usable);
  return grid.fits
      ? (width: _pageW, height: _pageH)
      : (width: _landscapeW, height: _landscapeH);
}

/// Draws a titled, bordered table on the cursor's pages. The header row is
/// shaded and repeated on every page; bold rows are drawn on a shaded
/// background (Totals).
void _renderGrid(
  _Pdf pdf,
  _Cursor c, {
  required String title,
  required String subtitle,
  required List<String> headers,
  required List<List<String>> rows,
  required List<double> widths,
  required Set<int> rightCols,
  required Set<int> boldRows,
  String? note,
}) {
  const m = _gridMargin;
  final usable = pdf.pageWidth - 2 * m;
  final n = headers.length;
  final body = _normalisedRows(n, rows);

  pdf.text(m, c.y, title, size: 14, bold: true, gray: 0.08);
  c.y += 18;
  for (final line in subtitle.split('\n')) {
    if (line.trim().isEmpty) continue;
    // Keep the line as written (its double spaces separate fields) unless it
    // is too wide for the table, then wrap it.
    final fits = textWidth(line, size: 9) <= usable + _fitEps;
    for (final part in fits ? [_clean(line)] : _wrapPx(line, usable, size: 9)) {
      pdf.text(m, c.y, part, size: 9, gray: 0.3);
      c.y += 12;
    }
  }
  c.y += 8;

  final grid = _gridColumns(headers, body, widths, rightCols, usable);
  final size = grid.size;
  final xs = grid.xs;
  final lineH = size * 1.3;
  final cap = size * 0.72;
  final limit = pdf.pageHeight - _mBottom;
  final colW = [for (var i = 0; i < n; i++) xs[i + 1] - xs[i] - 2 * _padX];

  List<List<String>> wrapCells(List<String> values, bool bold, int maxLines) =>
      [
        for (var i = 0; i < n; i++)
          _capLines(
            _wrapPx(values[i], colW[i], size: size, bold: bold),
            colW[i],
            size,
            bold,
            maxLines,
          ),
      ];

  double rowHeight(List<List<String>> cells) =>
      2 * _padY +
      cells.fold<int>(1, (a, lines) => math.max(a, lines.length)) * lineH;

  void draw(
    List<List<String>> cells,
    double top,
    double height,
    bool bold,
    double? fill,
  ) {
    for (var i = 0; i < n; i++) {
      final x0 = m + xs[i];
      final x1 = m + xs[i + 1];
      pdf.rect(
        x0,
        top,
        x1 - x0,
        height,
        fillGray: fill,
        strokeGray: _cellGray,
        lineWidth: 0.4,
      );
      final lines = cells[i];
      for (var j = 0; j < lines.length; j++) {
        final baseline = top + _padY + j * lineH + (lineH + cap) / 2;
        if (rightCols.contains(i)) {
          pdf.textRight(
            x1 - _padX,
            baseline,
            lines[j],
            size: size,
            bold: bold,
            gray: 0.1,
          );
        } else {
          pdf.text(
            x0 + _padX,
            baseline,
            lines[j],
            size: size,
            bold: bold,
            gray: 0.1,
          );
        }
      }
    }
  }

  final headCells = wrapCells(headers, true, 3);
  final headH = rowHeight(headCells);
  if (c.y + headH + lineH + 2 * _padY > limit) c.newPage();
  draw(headCells, c.y, headH, true, _headFill);
  c.y += headH;

  // The note follows the last row. Reserve its height there so the note never
  // lands alone at the top of an otherwise empty page.
  final noteLines = note == null || note.trim().isEmpty
      ? const <String>[]
      : _wrapPx(note, usable, size: 7.5);
  final noteReserve = noteLines.isEmpty ? 0.0 : 10 + 10.0 * noteLines.length;

  for (var idx = 0; idx < body.length; idx++) {
    final isBold = boldRows.contains(idx);
    final cells = wrapCells(body[idx], isBold, 4);
    final h = rowHeight(cells);
    final reserve = idx == body.length - 1 ? noteReserve : 0.0;
    if (c.y + h + reserve > limit) {
      c.newPage();
      draw(headCells, c.y, headH, true, _headFill);
      c.y += headH;
    }
    draw(cells, c.y, h, isBold, isBold ? _totalFill : null);
    c.y += h;
  }

  if (noteLines.isNotEmpty) {
    c.y += 10;
    for (final para in noteLines) {
      if (c.y + 10 > limit) c.newPage();
      pdf.text(m, c.y, para, size: 7.5, gray: 0.45);
      c.y += 10;
    }
  }
}

/// Generic bordered table PDF (Reports and Records lists).
///
/// [widths] are relative weights for the text columns; [rightCols] are the
/// numeric columns (right-aligned, never wrapped); [boldRows] are drawn bold on
/// a shaded background.
Uint8List tablePdfBytes({
  required String title,
  String subtitle = '',
  required List<String> headers,
  required List<List<String>> rows,
  required List<double> widths,
  Set<int> rightCols = const {},
  Set<int> boldRows = const {},
  String? note,
}) {
  final size = _tablePageSize(headers, rows, widths, rightCols);
  final pdf = _Pdf(pageWidth: size.width, pageHeight: size.height);
  final c = _Cursor(pdf);
  _renderGrid(
    pdf,
    c,
    title: title,
    subtitle: subtitle,
    headers: headers,
    rows: rows,
    widths: widths,
    rightCols: rightCols,
    boldRows: boldRows,
    note: note,
  );
  pdf.finish(title);
  return pdf.build();
}

// ---------------------------------------------------------------------------
// BAS statement and monthly report. The layout follows the desktop pdf.py:
// header block, GST, PAYG and wages columns, amounts owing and owed, payment
// or refund, then the OpenAusBAS footer. Fields follow the chosen BAS form.
// ---------------------------------------------------------------------------

const double _basRightCol = 300.0; // left edge of the right-hand column
const double _basCodeOff = 140.0; // code offset from a column's left edge
const double _basAmountOff = 168.0; // amount offset from a column's left edge
const double _basLabelW = 134.0; // widest label before it shrinks
const double _basColW = 198.0; // length of a rule under one column
const double _basRow = 17.0; // line height of a figure row
const double _basText = 9.5;
const double _basHead = 11.5;
const String basAppName = 'OpenAusBAS';
const String basProjectUrl = 'https://github.com/ThatPikaga/OpenAusBAS';

// Owing and owed rows, paired by position as on the form. Null is no entry.
const List<(String, String)> _oweRows = [
  ('1A', 'GST on sales'),
  ('1C', 'Wine Equalisation Tax'),
  ('1E', 'Luxury Car Tax'),
  ('4', 'PAYG Tax Withheld'),
  ('5A', 'PAYG Income Tax Instalment'),
  ('6A', 'Fringe Benefits Tax Instalment'),
  ('7', 'Deferred Company instalment'),
  ('7C', 'Fuel Tax Over Claim'),
];
const List<(String, String)?> _owedRows = [
  ('1B', 'GST on purchases'),
  ('1D', 'WET Refundable'),
  ('1F', 'LCT Refundable'),
  null,
  ('5B', 'Credit from PAYG Variation'),
  ('6B', 'Credit from FBT Variation'),
  null,
  ('7D', 'Fuel Tax Credit'),
];

const List<String> _calendarMonths = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

const List<String> _weekdayNames = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

String _moneyTxt(num value) => money(roundCents(value));

/// '51 824 753 556' for an 11-digit ABN; the trimmed text otherwise.
String _abnText(String abn) {
  final digits = abn.replaceAll(RegExp(r'\D'), '');
  if (digits.length == 11) {
    return '${digits.substring(0, 2)} ${digits.substring(2, 5)} '
        '${digits.substring(5, 8)} ${digits.substring(8)}';
  }
  return abn.trim().isEmpty ? 'n/a' : abn.trim();
}

String _taxYearText(int fyEnd) => '${fyEnd - 1} - $fyEnd';

/// "Tax Year Summary 2026 - 2027", or "Quarter 1 Jul-Sep 2026".
String basPeriodText(int fyEnd, int? quarter) {
  if (quarter == null) return 'Tax Year Summary ${_taxYearText(fyEnd)}';
  final year = quarter <= 2 ? fyEnd - 1 : fyEnd;
  final span = bas.quarterMonths[quarter]!.replaceAll('\u2013', '-');
  return 'Quarter $quarter $span $year';
}

/// "Wednesday, December 30, 2026 1:22 PM" for the footer.
String _printStamp(DateTime now) {
  final hour = now.hour % 12 == 0 ? 12 : now.hour % 12;
  final minute = now.minute.toString().padLeft(2, '0');
  final half = now.hour < 12 ? 'AM' : 'PM';
  return '${_weekdayNames[now.weekday - 1]}, '
      '${_calendarMonths[now.month - 1]} ${now.day}, ${now.year} '
      '$hour:$minute $half';
}

void _basRule(_Pdf pdf, double y, [double? x1, double? x2]) {
  pdf.line(
    x1 ?? _mLeft,
    y,
    x2 ?? pdf.pageWidth - _mRight,
    y,
    lineWidth: 0.6,
    gray: 0.45,
  );
}

void _basSection(_Pdf pdf, double x, double y, String text) {
  pdf.text(x, y, text, size: _basHead, bold: true, gray: 0.2);
}

/// One figure row: label, bold code and amount in fixed columns from [x].
void _basItem(
  _Pdf pdf,
  double x,
  double y,
  String label, {
  String? code,
  String? value,
  bool boldValue = false,
}) {
  var size = _basText;
  if (textWidth(label, size: size) > _basLabelW) size = 8.5;
  pdf.text(x, y, _fitText(label, _basLabelW, size), size: size, gray: 0.1);
  if (code != null) {
    pdf.text(x + _basCodeOff, y, code, size: _basText, bold: true, gray: 0.1);
  }
  if (value != null) {
    pdf.text(
      x + _basAmountOff,
      y,
      value,
      size: _basText,
      bold: boldValue,
      gray: 0.1,
    );
  }
}

void _basHeader(
  _Cursor c, {
  required String businessName,
  required String abn,
  required int fyEnd,
  required String title,
  required String period,
}) {
  c.pdf.text(_mLeft, c.y, title, size: 15, bold: true, gray: 0.15);
  c.y += 22;
  for (final (label, value) in [
    ('Business Name', businessName),
    ('ABN', _abnText(abn)),
    ('Tax Year', _taxYearText(fyEnd)),
    ('Time Period', period),
  ]) {
    c.pdf.text(_mLeft, c.y, label, size: _basText, gray: 0.25);
    c.pdf.text(_mLeft + _basCodeOff, c.y, value, size: _basText, gray: 0.25);
    c.y += 15;
  }
  c.y += 3;
  _basRule(c.pdf, c.y);
  c.y += 14;
}

/// OpenAusBAS branding, the version from the app build, the print time and
/// the project address.
void _basFooter(_Cursor c, DateTime now, String version) {
  c.ensure(70);
  c.y += 6;
  for (final (text, size, bold, gray) in [
    (basAppName, 9.5, true, 0.2),
    ('$basAppName version $version', 8.0, false, 0.35),
    (_printStamp(now), 8.0, false, 0.35),
    (basProjectUrl, 8.0, false, 0.35),
  ]) {
    c.pdf.text(_mLeft, c.y, text, size: size, bold: bold, gray: gray);
    c.y += 11;
  }
}

/// Renders a BAS statement like the desktop report.
///
/// [values] is `computeBas` output for the quarter (or the year when [quarter]
/// is null). [form] is a key of [bas.formCodes] and picks the optional fields.
/// [gstOptions] lists the GST options in use; the annual export can list
/// several. [paygSet] says whether the quarter has a PAYG instalment option;
/// null works it out from 5A. [g23Nil] marks an explicit varied-to-nil G23
/// even though its value is zero. [printedAt] and [appVersion] default to now
/// and the app version.
Uint8List basPdfBytes({
  required String businessName,
  required String abn,
  required int fyEnd,
  int? quarter,
  required Map<String, double> values,
  String form = bas.defaultForm,
  List<int> gstOptions = const [1],
  bool? paygSet,
  bool g23Nil = false,
  DateTime? printedAt,
  String? appVersion,
}) {
  final pdf = _Pdf();
  final c = _Cursor(pdf);
  final chosen = {
    for (final o in gstOptions)
      if (bas.gstOptionLabels.containsKey(o)) o,
  }.toList()..sort();
  final options = chosen.isEmpty ? [1] : chosen;
  double val(String key) => values[key] ?? 0.0;
  final payg = paygSet ?? (quarter == null || val('5A').abs() >= 0.005);
  final hasWages = bas.formHasWages(form);
  final title =
      'BAS - $businessName - FY ${fyLabel(fyEnd)}'
      '${quarter == null ? ' - Annual summary' : ' - ${bas.quarterNames[quarter]!.replaceAll('\u2013', '-')}'}';

  _basHeader(
    c,
    businessName: businessName,
    abn: abn,
    fyEnd: fyEnd,
    title: 'BUSINESS ACTIVITY STATEMENT',
    period: basPeriodText(fyEnd, quarter),
  );

  // ---- GST -----------------------------------------------------------------
  c.ensure(120);
  _basSection(pdf, _mLeft, c.y, 'GST');
  c.y += 18;
  final labelled = quarter != null || options.length > 1 || options.first != 1;
  for (final opt in options) {
    if (labelled) {
      c.ensure(_basRow);
      pdf.text(
        _mLeft,
        c.y,
        bas.gstOptionLabels[opt]!,
        size: _basText,
        gray: 0.1,
      );
      c.y += _basRow;
    }
    if (opt == 1) {
      const lines = [
        ('Total Sales', 'G1'),
        ('Export Sales', 'G2'),
        ('Other GST-free Sales', 'G3'),
        ('Capital Purchases', 'G10'),
        ('Non-Capital Purchases', 'G11'),
      ];
      for (final (label, code) in lines) {
        if (code == 'G2') {
          c.ensure(_basRow);
          _basItem(pdf, _mLeft, c.y, 'Does G1 Include GST?', value: 'No');
          c.y += _basRow;
        }
        c.ensure(_basRow);
        _basItem(
          pdf,
          _mLeft,
          c.y,
          label,
          code: code,
          value: _moneyTxt(val(code)),
        );
        c.y += _basRow;
      }
    } else if (opt == 2) {
      for (final note in bas.gstOption2Notes) {
        for (final line in _wrapPx(
          note,
          pdf.pageWidth - _mLeft - _mRight,
          size: _basText,
        )) {
          c.ensure(13);
          pdf.text(_mLeft, c.y, line, size: _basText, gray: 0.1);
          c.y += 13;
        }
      }
      c.y += 4;
    } else {
      c.ensure(_basRow * 4);
      _basItem(
        pdf,
        _mLeft,
        c.y,
        'GST Instalment',
        code: 'G21',
        value: _moneyTxt(val('G21')),
      );
      c.y += _basRow;
      if (val('G22') != 0) {
        _basItem(
          pdf,
          _mLeft,
          c.y,
          'Est. GST for year',
          code: 'G22',
          value: _moneyTxt(val('G22')),
        );
        c.y += _basRow;
      }
      if (val('G23') != 0 || g23Nil) {
        _basItem(
          pdf,
          _mLeft,
          c.y,
          'Varied GST instalment',
          code: 'G23',
          value: _moneyTxt(val('G23')),
        );
        c.y += _basRow;
      }
      if (val('G24') != 0) {
        final code = val('G24').round();
        final reason = [
          for (final (number, text) in bas.reasonCodes)
            if (number == code) text,
        ];
        _basItem(
          pdf,
          _mLeft,
          c.y,
          'Reason code for variation',
          code: 'G24',
          value: reason.isEmpty ? '$code' : reason.first,
        );
        c.y += _basRow;
      }
    }
  }
  _basRule(pdf, c.y);
  c.y += 14;

  // ---- PAYG instalments and wages -----------------------------------------
  c.ensure(150);
  _basSection(pdf, _mLeft, c.y, 'PAYG INCOME TAX INSTALMENTS');
  if (hasWages) {
    _basSection(pdf, _basRightCol, c.y, 'WAGES AND WITHHOLDING');
  }
  c.y += 18;
  final y0 = c.y;
  if (quarter == null) {
    _basItem(
      pdf,
      _mLeft,
      y0,
      'Annual PAYG income tax',
      code: '5A',
      value: _moneyTxt(val('5A')),
    );
  } else if (payg) {
    _basItem(
      pdf,
      _mLeft,
      y0,
      'PAYG Income Tax Instalment',
      code: '5A',
      value: _moneyTxt(val('5A')),
    );
  } else {
    pdf.text(
      _mLeft,
      y0,
      'No PAYG tax instalment option set',
      size: _basText,
      gray: 0.1,
    );
  }
  var bottom = y0;
  if (hasWages) {
    var wy = y0;
    for (final (label, code) in const [
      ('Total Salary and Wages', 'W1'),
      ('Amount Withheld from W1', 'W2'),
      ('Withheld no ABN Quoted', 'W4'),
      ('Other Amounts Withheld', 'W3'),
    ]) {
      _basItem(
        pdf,
        _basRightCol,
        wy,
        label,
        code: code,
        value: _moneyTxt(val(code)),
      );
      wy += _basRow;
    }
    final ruleY = wy - _basRow + 6;
    _basRule(pdf, ruleY, _basRightCol, _basRightCol + _basColW);
    _basItem(
      pdf,
      _basRightCol,
      ruleY + 14,
      'Total Withheld (W2+W4+W3)',
      code: 'W5',
      value: _moneyTxt(val('W5')),
    );
    bottom = ruleY + 14;
  }
  c.y = bottom + _basRow;
  _basRule(pdf, c.y);
  c.y += 14;

  // ---- amounts owing and owed ------------------------------------------------
  c.ensure(200);
  final gstLabel = options.contains(3) ? 'GST Instalment' : 'GST on sales';
  _basSection(pdf, _mLeft, c.y, 'AMOUNTS YOU OWE THE ATO');
  _basSection(pdf, _basRightCol, c.y, 'AMOUNTS THE ATO OWES YOU');
  c.y += 18;
  for (var i = 0; i < _oweRows.length; i++) {
    final owe = _oweRows[i];
    final owed = _owedRows[i];
    final left = bas.formShows(form, owe.$1) ? owe : null;
    final right = owed != null && bas.formShows(form, owed.$1) ? owed : null;
    if (left == null && right == null) continue;
    c.ensure(_basRow);
    if (left != null) {
      _basItem(
        pdf,
        _mLeft,
        c.y,
        left.$1 == '1A' ? gstLabel : left.$2,
        code: left.$1,
        value: _moneyTxt(val(bas.tokenValue[left.$1] ?? left.$1)),
      );
    }
    if (right != null) {
      _basItem(
        pdf,
        _basRightCol,
        c.y,
        right.$2,
        code: right.$1,
        value: _moneyTxt(val(right.$1)),
      );
    }
    c.y += _basRow;
  }
  c.y += 2;
  _basRule(pdf, c.y, _mLeft, _mLeft + _basColW);
  _basRule(pdf, c.y, _basRightCol, _basRightCol + _basColW);
  c.y += 13;
  _basItem(pdf, _mLeft, c.y, 'Total', code: '8A', value: _moneyTxt(val('8A')));
  _basItem(
    pdf,
    _basRightCol,
    c.y,
    'Total',
    code: '8B',
    value: _moneyTxt(val('8B')),
  );
  c.y += _basRow + 4;
  _basRule(pdf, c.y);
  c.y += 14;

  // ---- payment or refund ---------------------------------------------------
  c.ensure(110);
  final nine = val('9');
  final payable = nine > 0.005;
  _basSection(pdf, _mLeft, c.y, 'PAYMENT OR REFUND?');
  pdf.text(
    _basRightCol,
    c.y,
    payable
        ? 'This amount is payable to the ATO'
        : 'This amount is refundable to you from the ATO',
    size: _basText,
    gray: 0.1,
  );
  c.y += 19;
  _basItem(
    pdf,
    _mLeft,
    c.y,
    'Is 8A more than 8B?',
    value: payable ? 'YES' : 'NO',
  );
  _basItem(
    pdf,
    _basRightCol,
    c.y,
    payable ? 'Amount You Owe' : 'Your Refund Amount',
    code: '9',
    value: _moneyTxt(nine.abs()),
  );
  c.y += _basRow + 6;
  _basRule(pdf, c.y);
  c.y += 14;

  _basFooter(c, printedAt ?? DateTime.now(), appVersion ?? appVersionText());
  pdf.finish(title);
  return pdf.build();
}

/// One month's GST and PAYG withholding. Not part of the quarterly BAS.
///
/// [month] is the full month name, e.g. "December"; [values] is one month
/// from `bas.monthlyBas`.
Uint8List monthlyPdfBytes({
  required String businessName,
  required String abn,
  required int fyEnd,
  required String month,
  required Map<String, double> values,
  DateTime? printedAt,
  String? appVersion,
}) {
  final pdf = _Pdf();
  final c = _Cursor(pdf);
  double val(String key) => values[key] ?? 0.0;
  final upper = month.toUpperCase();

  _basHeader(
    c,
    businessName: businessName,
    abn: abn,
    fyEnd: fyEnd,
    title: 'MONTHLY BAS REPORT',
    period: month,
  );

  c.ensure(150);
  _basSection(pdf, _mLeft, c.y, 'GST SUMMARY FOR $upper');
  c.y += 18;
  for (final (label, code, value) in [
    ('Total Sales', 'G1', _moneyTxt(val('G1'))),
    ('Does G1 Include GST?', null, 'No'),
    ('Export Sales', 'G2', _moneyTxt(val('G2'))),
    ('Other GST-free Sales', 'G3', _moneyTxt(val('G3'))),
    ('Capital Purchases', 'G10', _moneyTxt(val('G10'))),
    ('Non-Capital Purchases', 'G11', _moneyTxt(val('G11'))),
    ('GST on Sales', '1A', _moneyTxt(val('1A'))),
    ('GST on Purchases', '1B', _moneyTxt(val('1B'))),
  ]) {
    c.ensure(_basRow);
    _basItem(pdf, _mLeft, c.y, label, code: code, value: value);
    c.y += _basRow;
  }
  c.y += 4;
  _basRule(pdf, c.y);
  c.y += 14;

  c.ensure(150);
  _basSection(pdf, _mLeft, c.y, 'WAGES AND WITHHOLDING FOR $upper');
  c.y += 18;
  for (final (label, code) in const [
    ('Total Salary and Wages', 'W1'),
    ('Amount Withheld from W1', 'W2'),
    ('Withheld no ABN Quoted', 'W4'),
    ('Other Amounts Withheld', 'W3'),
  ]) {
    c.ensure(_basRow);
    _basItem(pdf, _mLeft, c.y, label, code: code, value: _moneyTxt(val(code)));
    c.y += _basRow;
  }
  c.y += 6;
  _basRule(pdf, c.y, _mLeft, _mLeft + _basColW);
  c.y += 14;
  _basItem(
    pdf,
    _mLeft,
    c.y,
    'Total Withheld (W2+W4+W3)',
    code: 'W5',
    value: _moneyTxt(val('W5')),
  );
  c.y += _basRow + 4;
  _basRule(pdf, c.y);
  c.y += 14;

  _basFooter(c, printedAt ?? DateTime.now(), appVersion ?? appVersionText());
  pdf.finish('Monthly BAS - $businessName - FY ${fyLabel(fyEnd)} - $month');
  return pdf.build();
}

String _fmtMoney(num value) => money(roundCents(value));

// ---------------------------------------------------------------------------
// Records list PDFs (Income / Expenses / Wages)
// ---------------------------------------------------------------------------

Uint8List recordsPdfBytes({
  required String kind,
  required List<Map<String, Object?>> rows,
  required String businessName,
  required String abn,
  required int fyEnd,
  int? quarter,
  String search = '',
}) {
  final fy = fyLabel(fyEnd);
  final titleKind = kind.isEmpty
      ? kind
      : kind[0].toUpperCase() + kind.substring(1);
  final title = '$titleKind report';
  final period = quarter == null
      ? 'All year'
      : '${bas.quarterShort[quarter]} ${bas.quarterMonths[quarter]}';
  final abnText = abn.trim().isEmpty ? 'n/a' : abn.trim();
  var subtitle = '$businessName  ABN $abnText  FY $fy  $period';
  if (search.trim().isNotEmpty) {
    subtitle += '  Search: "${search.trim()}"';
  }

  final List<double> widths;
  final Set<int> moneyCols;
  final Set<int> rightCols;
  switch (kind) {
    case 'income':
      widths = const [9, 15, 11, 11, 10, 10, 10, 10, 16];
      moneyCols = const {2, 3, 4, 5, 6, 7};
      rightCols = moneyCols;
    case 'expenses':
      widths = const [9, 15, 10, 9, 6, 10.5, 9, 9, 16];
      moneyCols = const {2, 3, 5, 6, 7};
      rightCols = const {2, 3, 4, 5, 6, 7}; // column 4 is the business-use %
    case 'wages':
      widths = const [9, 14, 10, 10, 10, 10, 11, 9, 16];
      moneyCols = const {2, 3, 4, 5, 6, 7};
      rightCols = moneyCols;
    default:
      throw ArgumentError('unknown PDF kind $kind');
  }
  final headers = recordsHead(kind);
  final cells = [for (final r in rows) recordCells(kind, r)];

  final outRows = <List<String>>[
    for (final row in cells)
      [
        for (var i = 0; i < headers.length; i++)
          moneyCols.contains(i)
              ? _fmtMoney(asDouble(row[i]))
              : kind == 'expenses' && i == 4
              ? '${asInt(row[i])}%'
              : (row[i] ?? '').toString(),
      ],
  ];
  final totalRow = List<String>.filled(headers.length, '');
  totalRow[0] = 'Total';
  for (final i in moneyCols) {
    var sum = 0.0;
    for (final row in cells) {
      sum += roundCents(asDouble(row[i]));
    }
    totalRow[i] = _fmtMoney(sum);
  }
  outRows.add(totalRow);

  return tablePdfBytes(
    title: title,
    subtitle: subtitle,
    headers: headers,
    rows: outRows,
    widths: widths,
    rightCols: rightCols,
    boldRows: {outRows.length - 1},
    note: 'Generated from your own .qbs data. Not financial advice.',
  );
}

// ---------------------------------------------------------------------------
// Reports PDF
// ---------------------------------------------------------------------------

Uint8List reportPdfBytes(
  ReportResult report, {
  required String businessName,
  required String abn,
  required int fyEnd,
}) {
  final abnText = abn.trim().isEmpty ? 'n/a' : abn.trim();
  final subtitle = '$businessName  ABN $abnText  FY ${fyLabel(fyEnd)}';
  final rows = <List<String>>[
    for (final row in report.rows) List<String>.from(row),
  ];
  final bold = <int>{...report.boldRows};
  final grid = report.grid;
  if (grid != null && grid.isNotEmpty) {
    final columns = report.headers.length - 1;
    if (columns > 0) {
      final sums = List<double>.filled(columns, 0);
      for (final values in grid.values) {
        for (var i = 0; i < columns && i < values.length; i++) {
          sums[i] += values[i];
        }
      }
      rows.add([
        'Total',
        for (final value in sums) value.abs() > 1e-9 ? _fmtMoney(value) : '-',
      ]);
      bold.add(rows.length - 1);
    }
  }
  final widths = <double>[
    28,
    for (var i = 1; i < report.headers.length; i++) 12,
  ];
  return tablePdfBytes(
    title: report.title,
    subtitle: subtitle,
    headers: report.headers,
    rows: rows,
    widths: widths,
    rightCols: {for (var i = 1; i < report.headers.length; i++) i},
    boldRows: bold,
    note: 'Generated from your own .qbs data. Not financial advice.',
  );
}
