"""Check a reviewed adiabatic conductor I²t withstand bound."""

from .electrical_report_models import ElectricalCheck
from .fuse_clearing_models import FuseClearingCoordination
from .rating_utilization import exact_measure, finite_fraction_display


def conductor_withstand_check(
    coordination: FuseClearingCoordination, check_id: str
) -> ElectricalCheck | None:
    """Ensure the declared withstand does not exceed the calculated bound."""
    conductor = coordination.conductor_withstand
    if conductor is None:
        return None
    bound = (
        exact_measure(conductor.minimum_k_a_sqrt_s_per_mm2)
        * exact_measure(conductor.minimum_cross_section_mm2)
    ) ** 2
    display = finite_fraction_display(bound)
    text = f"{display:g} A²s" if display is not None else "outside report range"
    return ElectricalCheck(
        id=check_id,
        status="PASS" if exact_measure(coordination.minimum_withstand_a2s) <= bound else "FAIL",
        detail=(
            f"Declared withstand {coordination.minimum_withstand_a2s:g} A²s must not exceed "
            f"the adiabatic k²S² bound {text}. Basis: {conductor.basis}. "
            "Applicability requires reviewed conductor material and temperature limits."
        ),
        observed=display,
        unit="A²s",
    )
