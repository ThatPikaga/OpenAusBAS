"""Australian Business Number checksum validation (ATO modulus 89)."""
import re

WEIGHTS = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)


def digits(abn):
    return re.sub(r"\D", "", str(abn or ""))


def valid_abn(abn):
    d = digits(abn)
    if len(d) != 11 or d[0] == "0":
        return False
    nums = [int(c) for c in d]
    nums[0] -= 1
    return sum(n * w for n, w in zip(nums, WEIGHTS)) % 89 == 0


def format_abn(abn):
    d = digits(abn)
    return " ".join((d[:2], d[2:5], d[5:8], d[8:])) if len(d) == 11 else str(abn or "")
