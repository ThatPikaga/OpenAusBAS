/// Australian Business Number checksum validation (ATO modulus 89).
const List<int> _weights = [10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19];

String abnDigits(String? abn) => (abn ?? '').replaceAll(RegExp(r'\D'), '');

bool validAbn(String? abn) {
  final d = abnDigits(abn);
  if (d.length != 11 || d.startsWith('0')) return false;
  final nums = d.split('').map(int.parse).toList();
  nums[0] -= 1;
  var sum = 0;
  for (var i = 0; i < 11; i++) {
    sum += nums[i] * _weights[i];
  }
  return sum % 89 == 0;
}

String formatAbn(String? abn) {
  final d = abnDigits(abn);
  if (d.length != 11) return abn ?? '';
  return '${d.substring(0, 2)} ${d.substring(2, 5)} '
      '${d.substring(5, 8)} ${d.substring(8)}';
}
