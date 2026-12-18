"""Bound excess charge drawn during simultaneous rectangular startup."""

from fractions import Fraction

from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import PowerRail
from .power_startup_envelope import finite_power_measure


def rail_startup_charge_check(rail: PowerRail) -> ElectricalCheck | None:
    if rail.startup_excess_charge_limit_c is None:
        return None
    charge = sum(
        (
            max(Fraction(0), Fraction(str(load.startup_a)) - Fraction(str(load.steady_a)))
            * Fraction(str(load.startup_s))
            for load in rail.loads
        ),
        Fraction(0),
    )
    limit = Fraction(str(rail.startup_excess_charge_limit_c))
    return ElectricalCheck(
        id=f"power/{rail.id}/startup-excess-charge",
        status="PASS" if charge <= limit else "FAIL",
        detail=f"Startup excess charge is {charge} C against {limit} C. "
        f"Basis: {rail.startup_excess_charge_basis}.",
        observed=finite_power_measure(charge),
        unit="C",
    )
