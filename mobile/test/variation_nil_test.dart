import 'package:bas_mate/core/bas.dart' as bas;
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('varied to nil in the BAS calculator', () {
    test('explicit nil G23 overrides the G22 estimate and G21', () {
      final extras = <Map<String, Object?>>[
        {'label': 'gst_option', 'quarter': 1, 'amount': 3.0},
        {'label': 'G21', 'quarter': 1, 'amount': 400.0},
        {'label': 'G22', 'quarter': 1, 'amount': 2000.0},
        {'label': bas.nilMarkerLabel('G23'), 'quarter': 1, 'amount': 1.0},
      ];
      final v = bas.computeBas(extras: extras, fyEnd: 2025, quarter: 1);
      expect(v['1A'], 0);
      expect(v['G23'], 0);
      expect(bas.gstInstalment(extras, 1), 0);
    });

    test('a legacy zero G23 row still means blank (the G22 estimate)', () {
      final extras = <Map<String, Object?>>[
        {'label': 'gst_option', 'quarter': 1, 'amount': 3.0},
        {'label': 'G22', 'quarter': 1, 'amount': 2000.0},
        {'label': 'G23', 'quarter': 1, 'amount': 0.0},
      ];
      final v = bas.computeBas(extras: extras, fyEnd: 2025, quarter: 1);
      expect(v['1A'], 500);
      expect(v['G23'], 500);
    });

    test('a marker beside a plain label row is not nil', () {
      // The desktop app saving a blank field writes a 0 row; that must win
      // over a stale marker so the full instalment stays payable.
      final extras = <Map<String, Object?>>[
        {'label': 'gst_option', 'quarter': 1, 'amount': 3.0},
        {'label': 'G22', 'quarter': 1, 'amount': 2000.0},
        {'label': 'G23', 'quarter': 1, 'amount': 0.0},
        {'label': bas.nilMarkerLabel('G23'), 'quarter': 1, 'amount': 1.0},
      ];
      expect(bas.extraIsNil(extras, 'G23', 1), isFalse);
      final v = bas.computeBas(extras: extras, fyEnd: 2025, quarter: 1);
      expect(v['1A'], 500);
    });

    test('explicit nil T9 overrides T8 and T7', () {
      final extras = <Map<String, Object?>>[
        {'label': 'T7', 'quarter': 1, 'amount': 1000.0},
        {'label': 'T8', 'quarter': 1, 'amount': 800.0},
        {'label': bas.nilMarkerLabel('T9'), 'quarter': 1, 'amount': 1.0},
      ];
      final v = bas.computeBas(extras: extras, fyEnd: 2025, quarter: 1);
      expect(v['5A'], 0);
      expect(bas.paygOptionSet(extras, 1), isTrue);
    });

    test('a legacy zero T9 row is blank, so T8 still applies', () {
      final extras = <Map<String, Object?>>[
        {'label': 'T7', 'quarter': 1, 'amount': 1000.0},
        {'label': 'T8', 'quarter': 1, 'amount': 800.0},
        {'label': 'T9', 'quarter': 1, 'amount': 0.0},
      ];
      final v = bas.computeBas(extras: extras, fyEnd: 2025, quarter: 1);
      expect(v['5A'], 800);
      expect(bas.extraIsNil(extras, 'T9', 1), isFalse);
    });
  });
}
