"""Link a reviewed transient initial temperature to steady-state heating."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def transient_initial_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Require the initial bound to cover the explicitly linked steady state."""
    transient, steady = requirement.transient_thermal, requirement.thermal_budget
    if transient is None or transient.initial_thermal_reference is None:
        return None
    id_ = f"{base}/transient-initial-temperature"
    if not evidence_matches or steady is None:
        return ElectricalCheck(
            id=id_,
            status="NOT_APPLICABLE",
            detail="Verified identity and steady thermal budget required.",
        )
    temperature = exact_measure(steady.maximum_ambient_c) + exact_measure(
        requirement.maximum_expected_power_w
    ) * exact_measure(steady.thermal_resistance_c_per_w)
    display = finite_fraction_display(temperature)
    return ElectricalCheck(
        id=id_,
        status="PASS"
        if temperature <= exact_measure(transient.initial_component_temperature_c)
        else "FAIL",
        detail=(
            f"Reviewed steady temperature {display if display is not None else 'outside report range'} °C "
            f"must fit transient initial bound {transient.initial_component_temperature_c:g} °C. "
            f"Thermal basis: {steady.thermal_model_basis}. Initial basis: {transient.initial_temperature_basis}."
        ),
        observed=display,
        unit="°C",
    )
