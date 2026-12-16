"""Reviewed first-order RC settling-time budgets under resistive terminations."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import TYPE_CHECKING

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel

if TYPE_CHECKING:
    from decimal import Decimal

    from .rc_filter_models import RcFilterRequirement, RcFilterTerminations


class RcSettlingBudget(StrictModel):
    """Required number of time constants and maximum allowed settling time."""

    required_time_constants: ElectricalPositive
    maximum_settling_ns: ElectricalPositive
    basis: NonEmptyText


def rc_settling_maximum_ns(
    resistance: Decimal,
    capacitance_pf: Decimal,
    resistor_tolerance: float,
    capacitor_tolerance: float,
    term: RcFilterTerminations,
    time_constants: float,
) -> Fraction:
    """Bound k * ((Rs + R) || RL) * C using independent upper bounds."""
    series = Fraction(resistance) * (1 + Fraction(str(resistor_tolerance)) / 100) + Fraction(
        str(term.source_maximum_ohms)
    )
    load = Fraction(str(term.load_maximum_ohms))
    capacitance = Fraction(capacitance_pf) * (1 + Fraction(str(capacitor_tolerance)) / 100)
    constants = Fraction(str(time_constants))
    if min(series, load, capacitance, constants) <= 0 or not (
        0 <= resistor_tolerance < 100 and 0 <= capacitor_tolerance < 100
    ):
        raise ValueError("Invalid RC settling bounds")
    return constants * series * load / (series + load) * capacitance / 1000


def evaluate_rc_settling(
    requirement: RcFilterRequirement,
    resistance: Decimal | None,
    capacitance_pf: Decimal | None,
    incomplete: bool,
) -> tuple[float | None, str | None, bool]:
    """Compare exact bounds before rounding the reported result."""
    budget = requirement.settling_budget
    if budget is None or incomplete or resistance is None or capacitance_pf is None:
        return None, None, True
    if (
        requirement.terminations is None
        or requirement.resistor_tolerance_percent is None
        or requirement.capacitor_tolerance_percent is None
    ):
        return None, "RC settling requires terminations and component tolerances", False
    try:
        exact = rc_settling_maximum_ns(
            resistance,
            capacitance_pf,
            requirement.resistor_tolerance_percent,
            requirement.capacitor_tolerance_percent,
            requirement.terminations,
            budget.required_time_constants,
        )
        value = float(exact)
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Unsupported RC settling time")
    except (ValueError, OverflowError):
        return None, "RC settling time exceeds supported numeric range", False
    if exact > Fraction(str(budget.maximum_settling_ns)):
        return value, "Calculated RC settling time exceeds authored budget", True
    return value, None, True
