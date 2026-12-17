"""Compute KiCad rectangular paste aperture dimensions in integer nanometers."""

from fractions import Fraction


def rectangular_paste_dimensions(
    size_nm: tuple[int, int], margin_nm: int, ratio_ppm: int
) -> tuple[int, int]:
    """Apply per-axis margin and ratio with native nearest-integer rounding."""
    if min(size_nm) <= 0:
        raise ValueError("Paste aperture requires positive copper dimensions")

    def axis(size: int) -> int:
        proportional = Fraction(size * ratio_ppm, 1_000_000)
        magnitude = abs(proportional)
        rounded = (2 * magnitude.numerator + magnitude.denominator) // (2 * magnitude.denominator)
        signed = rounded if proportional >= 0 else -rounded
        expansion = max(-(size // 2), margin_nm + signed)
        return size + 2 * expansion

    return axis(size_nm[0]), axis(size_nm[1])
