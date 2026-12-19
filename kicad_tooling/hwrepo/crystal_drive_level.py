"""Reviewed crystal drive-level dissipation screen."""

import math
from fractions import Fraction

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class CrystalDriveLevel(StrictModel):
    """Reviewed RMS motional current and ESR bounds at operating conditions."""

    maximum_motional_current_rms_a: NonNegativeMeasure
    maximum_crystal_esr_ohms: ElectricalPositive
    allowable_drive_w: ElectricalPositive
    maximum_utilization_fraction: ElectricalPositive
    conditions: NonEmptyText
    basis: NonEmptyText

    @model_validator(mode="after")
    def utilization_bounded(self) -> "CrystalDriveLevel":
        if self.maximum_utilization_fraction > 1:
            raise ValueError("Crystal drive utilization must be at most one")
        return self


def crystal_drive_power(level: CrystalDriveLevel) -> Fraction:
    """Bound motional dissipation as RMS current squared times ESR."""
    return Fraction(str(level.maximum_motional_current_rms_a)) ** 2 * Fraction(
        str(level.maximum_crystal_esr_ohms)
    )


def crystal_drive_issue(level: CrystalDriveLevel) -> str | None:
    if crystal_drive_power(level) > Fraction(str(level.allowable_drive_w)) * Fraction(
        str(level.maximum_utilization_fraction)
    ):
        return "Crystal drive power exceeds the reviewed allowance"
    return None


def bounded_crystal_drive_power(level: CrystalDriveLevel) -> float:
    """Convert the exact power only when it remains representable."""
    exact = crystal_drive_power(level)
    value = float(exact)
    if not math.isfinite(value) or (exact > 0 and value == 0):
        raise ValueError("Unsupported crystal drive power")
    return value
