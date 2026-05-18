"""
Display formatting helpers for the Luma DealFlow dashboard.
"""
from typing import Union


def format_usd(value: Union[int, float, str, None]) -> str:
    """Format a number as USD with dot thousand separators, no cents.

    Handles ints, floats, numeric strings, and None. Returns "—" for
    missing/invalid values.

    Examples:
        >>> format_usd(1_000_000)
        '$1.000.000'
        >>> format_usd(None)
        '—'
        >>> format_usd("2000000")
        '$2.000.000'
    """
    if value is None:
        return "—"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    return f"${num:,.0f}".replace(",", ".")
