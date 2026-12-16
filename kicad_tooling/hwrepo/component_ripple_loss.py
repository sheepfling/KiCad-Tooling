"""Compare an authored RMS ripple and ESR loss bound with a power allowance."""

from decimal import Decimal
from fractions import Fraction

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import fractional_rating_utilization, utilization_text


def ripple_loss_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Compare I²ESR using reviewed bounds only for the matching native part."""
    current = requirement.maximum_expected_ripple_current_a_rms
    esr = requirement.ripple_esr_max_ohm
    allowance = requirement.ripple_loss_allowable_w
    if esr is None or allowance is None or current is None:
        return None
    check_id = f"{base}/ripple-loss"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Ripple loss was not compared because native identity or pins differ.",
        )
    loss = Fraction(Decimal(str(current))) ** 2 * Fraction(Decimal(str(esr)))
    utilization, passed = fractional_rating_utilization(
        loss, allowance, requirement.maximum_utilization_fraction
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"Reviewed {current:g} A RMS and {esr:g} ohm maximum ESR use "
            f"{utilization_text(utilization)} of the {allowance:g} W loss allowance; "
            f"limit {requirement.maximum_utilization_fraction:g}. Basis: {requirement.ripple_loss_basis}."
        ),
        observed=utilization,
        unit="fraction",
    )
