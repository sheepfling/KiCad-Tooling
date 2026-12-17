"""Compare summed frequency-band capacitor losses against a reviewed limit."""

from fractions import Fraction

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, fractional_rating_utilization, utilization_text


def ripple_spectrum_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    spectrum = requirement.ripple_spectrum
    if spectrum is None:
        return None
    check_id = f"{base}/ripple-spectrum-loss"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Ripple spectrum was not compared because native identity or pins differ.",
        )
    loss = sum(
        (
            exact_measure(band.maximum_current_a_rms) ** 2 * exact_measure(band.maximum_esr_ohm)
            for band in spectrum.bands
        ),
        Fraction(0),
    )
    utilization, passed = fractional_rating_utilization(
        loss, spectrum.allowable_loss_w, requirement.maximum_utilization_fraction
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"Summed band I²ESR loss uses {utilization_text(utilization)} of the "
            f"{spectrum.allowable_loss_w:g} W allowance; limit "
            f"{requirement.maximum_utilization_fraction:g}. Spectrum: {spectrum.spectrum_basis}. "
            f"Allowance: {spectrum.allowance_basis}."
        ),
        observed=utilization,
        unit="fraction",
    )
