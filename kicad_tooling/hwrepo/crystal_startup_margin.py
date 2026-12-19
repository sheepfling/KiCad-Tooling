"""Reviewed crystal oscillator startup margin from negative resistance and ESR."""

import math
from fractions import Fraction

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CrystalStartupMargin(StrictModel):
    """Project-reviewed bounds at the specified operating conditions."""

    minimum_negative_resistance_magnitude_ohms: ElectricalPositive
    maximum_crystal_esr_ohms: ElectricalPositive
    minimum_margin_ratio: ElectricalPositive
    conditions: NonEmptyText
    basis: NonEmptyText


def crystal_startup_margin_ratio(requirement: CrystalStartupMargin) -> Fraction:
    """Return the conservative magnitude-to-ESR ratio."""
    return Fraction(str(requirement.minimum_negative_resistance_magnitude_ohms)) / Fraction(
        str(requirement.maximum_crystal_esr_ohms)
    )


def crystal_startup_margin_issue(requirement: CrystalStartupMargin) -> str | None:
    if crystal_startup_margin_ratio(requirement) < Fraction(str(requirement.minimum_margin_ratio)):
        return "Crystal startup resistance margin is below the reviewed minimum"
    return None


def bounded_crystal_startup_ratio(requirement: CrystalStartupMargin) -> float:
    """Convert the reviewed ratio only when it is representable."""
    ratio = float(crystal_startup_margin_ratio(requirement))
    if not math.isfinite(ratio) or ratio <= 0:
        raise ValueError("Unsupported crystal startup ratio")
    return ratio
