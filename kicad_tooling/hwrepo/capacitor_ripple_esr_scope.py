"""Check the temperature range covered by reviewed capacitor ESR bounds."""

from fractions import Fraction

from .capacitor_ripple_thermal_models import CapacitorRippleThermal
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def ripple_esr_scope_check(
    thermal: CapacitorRippleThermal,
    temperature: Fraction,
    base: str,
    applicable: bool,
) -> ElectricalCheck | None:
    scope = thermal.esr_temperature_scope
    if scope is None:
        return None
    if not applicable:
        return ElectricalCheck(
            id=f"{base}/ripple-esr-temperature-scope",
            status="NOT_APPLICABLE",
            detail="Native identity or ripple frequency coverage differs.",
        )
    covered = scope.minimum_esr_c <= scope.minimum_ambient_c and temperature <= exact_measure(
        scope.maximum_esr_c
    )
    return ElectricalCheck(
        id=f"{base}/ripple-esr-temperature-scope",
        status="PASS" if covered else "FAIL",
        detail=(
            f"Ambient lower bound {scope.minimum_ambient_c:g} C and calculated node upper "
            f"bound must fit ESR scope {scope.minimum_esr_c:g}–{scope.maximum_esr_c:g} C. "
            f"Basis: {scope.basis}."
        ),
    )
