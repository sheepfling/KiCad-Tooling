"""Bound absolute stopband gain for a reviewed first-order terminated RC filter."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from decimal import Decimal

    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations

# Same precision as the mapped RC corner calculation.
_TAU = Fraction("6.2831853071795864769252867665590057683943387987502")


class RcStopbandRequirement(StrictModel):
    """Maximum absolute voltage gain at a reviewed frequency."""

    frequency_hz: ElectricalPositive
    maximum_gain: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    basis: NonEmptyText


def rc_stopband_gain_squared_maximum(
    resistance: Decimal,
    capacitance_pf: Decimal,
    resistor_tolerance: float,
    capacitor_tolerance: float,
    term: RcFilterTerminations,
    frequency_hz: float,
) -> Fraction:
    """Maximize absolute gain squared at independent minimum R, C and source, maximum load."""
    series = Fraction(resistance) * (1 - Fraction(str(resistor_tolerance)) / 100) + Fraction(
        str(term.source_minimum_ohms)
    )
    load = Fraction(str(term.load_maximum_ohms))
    capacitance = Fraction(capacitance_pf) * (1 - Fraction(str(capacitor_tolerance)) / 100)
    omega = _TAU * Fraction(str(frequency_hz))
    if not (
        min(series, load, capacitance, omega) > 0
        and 0 <= resistor_tolerance < 100
        and 0 <= capacitor_tolerance < 100
    ):
        raise ValueError("Invalid RC stopband bounds")
    return 1 / ((1 + series / load) ** 2 + (omega * capacitance / 10**12 * series) ** 2)


def evaluate_rc_stopband(
    requirement: RcFilterRequirement,
    resistance: Decimal | None,
    capacitance_pf: Decimal | None,
    incomplete: bool,
) -> tuple[float | None, str | None, bool]:
    """Compare squared gain before rounding the reported amplitude."""
    stopband = requirement.stopband
    if stopband is None or incomplete or resistance is None or capacitance_pf is None:
        return None, None, True
    if (
        requirement.terminations is None
        or requirement.resistor_tolerance_percent is None
        or requirement.capacitor_tolerance_percent is None
    ):
        return None, "RC stopband requires terminations and component tolerances", False
    try:
        exact = rc_stopband_gain_squared_maximum(
            resistance,
            capacitance_pf,
            requirement.resistor_tolerance_percent,
            requirement.capacitor_tolerance_percent,
            requirement.terminations,
            stopband.frequency_hz,
        )
        gain = math.sqrt(float(exact))
        if not math.isfinite(gain) or gain <= 0:
            raise ValueError("Unsupported RC stopband gain")
    except (ValueError, OverflowError):
        return None, "RC stopband gain exceeds supported numeric range", False
    if exact > Fraction(str(stopband.maximum_gain)) ** 2:
        return gain, "Calculated RC stopband gain exceeds authored limit", True
    return gain, None, True
