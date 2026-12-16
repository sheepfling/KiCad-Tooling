"""Bound minimum absolute passband gain for a terminated first-order RC filter."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rc_transfer import rc_transfer_gain_squared

if TYPE_CHECKING:
    from decimal import Decimal

    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations


class RcPassbandRequirement(StrictModel):
    """Minimum absolute voltage gain at a reviewed frequency."""

    frequency_hz: ElectricalPositive
    minimum_gain: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def rc_passband_gain_squared_minimum(
    resistance: Decimal,
    capacitance_pf: Decimal,
    resistor_tolerance: float,
    capacitor_tolerance: float,
    term: RcFilterTerminations,
    frequency_hz: float,
) -> Fraction:
    """Minimize absolute gain squared at maximum series and C, minimum load."""
    if not (0 <= resistor_tolerance < 100 and 0 <= capacitor_tolerance < 100):
        raise ValueError("Invalid RC passband tolerances")
    series = Fraction(resistance) * (1 + Fraction(str(resistor_tolerance)) / 100) + Fraction(
        str(term.source_maximum_ohms)
    )
    capacitance = Fraction(capacitance_pf) * (1 + Fraction(str(capacitor_tolerance)) / 100)
    return rc_transfer_gain_squared(
        series, Fraction(str(term.load_minimum_ohms)), capacitance, frequency_hz
    )


def evaluate_rc_passband(
    requirement: RcFilterRequirement,
    resistance: Decimal | None,
    capacitance_pf: Decimal | None,
    incomplete: bool,
) -> tuple[float | None, str | None, bool]:
    """Compare exact squared gain against the authored minimum."""
    limit = requirement.passband
    if limit is None or incomplete or resistance is None or capacitance_pf is None:
        return None, None, True
    if (
        requirement.terminations is None
        or requirement.resistor_tolerance_percent is None
        or requirement.capacitor_tolerance_percent is None
    ):
        return None, "RC passband requires terminations and component tolerances", False
    try:
        exact = rc_passband_gain_squared_minimum(
            resistance,
            capacitance_pf,
            requirement.resistor_tolerance_percent,
            requirement.capacitor_tolerance_percent,
            requirement.terminations,
            limit.frequency_hz,
        )
        gain = math.sqrt(float(exact))
        if not math.isfinite(gain) or gain <= 0:
            raise ValueError("Unsupported RC passband gain")
    except (ValueError, OverflowError):
        return None, "RC passband gain exceeds supported numeric range", False
    if exact < Fraction(str(limit.minimum_gain)) ** 2:
        return gain, "Calculated RC passband gain is below authored limit", True
    return gain, None, True
