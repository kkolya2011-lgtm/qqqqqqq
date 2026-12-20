"""Shared formatting helpers.

Kept in its own module so both the web API and the bot handlers can use it
without importing each other.
"""
from __future__ import annotations


def fmt_ton(value: float | int | None) -> str:
    """Format a TON amount: whole numbers stay whole, fractions keep up to 4 decimals."""
    v = float(value or 0)
    if v == int(v):
        return str(int(v))
    return f"{v:.4f}".rstrip("0").rstrip(".")


def fmt_pct(value: float | int | None, digits: int = 1) -> str:
    """Format a percentage without trailing zeros."""
    v = float(value or 0)
    s = f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return s or "0"
