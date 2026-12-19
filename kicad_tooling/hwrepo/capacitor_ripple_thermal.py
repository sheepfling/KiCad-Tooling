"""Screen a reviewed capacitor thermal node using banded ripple losses."""

from .capacitor_ripple_loss import ripple_band_loss
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def ripple_thermal_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    spectrum = requirement.ripple_spectrum
    thermal = spectrum.thermal if spectrum is not None else None
    if spectrum is None or thermal is None:
        return None
    check_id = f"{base}/ripple-spectrum-thermal"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Native identity or ripple frequency coverage differs.",
        )
    loss = ripple_band_loss(spectrum) + exact_measure(thermal.maximum_other_loss_w)
    temperature = exact_measure(thermal.maximum_ambient_c) + loss * exact_measure(
        thermal.thermal_resistance_c_per_w
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if temperature <= exact_measure(thermal.maximum_node_c) else "FAIL",
        detail=(
            f"Ambient plus total loss times thermal resistance must fit the "
            f"{thermal.maximum_node_c:g} C node limit. Node: {thermal.node_basis}. "
            f"Thermal model: {thermal.thermal_basis}. Other loss: {thermal.other_loss_basis}."
        ),
        observed=finite_fraction_display(temperature),
        unit="C",
    )
