"""Small dependency-free helpers shared across the application modules."""
from decimal import ROUND_HALF_UP, Decimal


def to_float(value, default=0.0):
    """Return ``float(value)``, or ``default`` for None/unparseable values."""
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_bool(value, default=False):
    """Read a loose settings/flag value as a boolean."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return default


def round_money(value):
    """Round a numeric value to cents using standard half-up rounding."""
    try:
        return float(Decimal(str(value)).quantize(Decimal("0.01"),
                                                  rounding=ROUND_HALF_UP))
    except Exception:
        return 0.0


def format_currency(value, round_dp=None):
    """Format a dollar amount with a leading ``-`` for negative values."""
    amount = float(value or 0.0)
    if round_dp is not None:
        amount = round(amount, round_dp)
    return f"-${abs(amount):,.2f}" if amount < 0 else f"${amount:,.2f}"


def format_fy(tax_year):
    """Display a tax year as ``2025 - 2026``."""
    return f"{tax_year - 1} - {tax_year}"
