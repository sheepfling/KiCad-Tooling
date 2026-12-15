"""Shared integer-nanometer conversion for native PCB fabrication settings."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


def distance_nanometers(value: float | str, description: str) -> int:
    """Convert a finite millimeter value to exact integer nanometers."""
    try:
        nanometers = Decimal(str(value)) * Decimal(1_000_000)
    except InvalidOperation as exc:
        raise ValueError(f"{description} is not a finite decimal") from exc
    if not nanometers.is_finite() or nanometers < 0:
        raise ValueError(f"{description} must be a non-negative finite value")
    if nanometers != nanometers.to_integral_value():
        raise ValueError(f"{description} exceeds integer-nanometer precision")
    return int(nanometers)
