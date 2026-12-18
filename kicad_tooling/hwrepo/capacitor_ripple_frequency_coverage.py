"""Check reviewed ripple frequency inventory against the modeled bands."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck


def ripple_frequency_coverage_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Require each independently listed frequency to fall in one closed band."""
    spectrum = requirement.ripple_spectrum
    if spectrum is None or not spectrum.required_frequency_hz:
        return None
    check_id = f"{base}/ripple-frequency-coverage"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id, status="NOT_APPLICABLE", detail="Native part or pins differ."
        )
    missing = tuple(
        frequency
        for frequency in sorted(spectrum.required_frequency_hz)
        if not any(band.minimum_hz <= frequency <= band.maximum_hz for band in spectrum.bands)
    )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if missing else "PASS",
        detail=(
            f"Unmodeled reviewed ripple frequencies: {', '.join(f'{f:g}' for f in missing)} Hz. "
            if missing
            else "Every reviewed ripple frequency is covered by a band. "
        )
        + f"Inventory basis: {spectrum.frequency_inventory_basis}.",
    )
