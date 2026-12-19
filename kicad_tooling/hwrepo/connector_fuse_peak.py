"""Coordinate a verified fuse's peak let-through with contact withstand."""

from .component_rating_models import ComponentPowerRatingAnalysis
from .connector_fuse_withstand import ConnectorFuseWithstand
from .electrical_report_models import ElectricalCheck


def connector_fuse_peak_check(
    limit: ConnectorFuseWithstand,
    fuse_requirements: ComponentPowerRatingAnalysis | None,
    check_id: str,
    *,
    withstand_verified: bool,
) -> ElectricalCheck | None:
    peak_limit = limit.peak_limit
    if peak_limit is None:
        return None
    if not withstand_verified or fuse_requirements is None:
        return ElectricalCheck(
            id=check_id, status="FAIL", detail="Verified fuse withstand is required."
        )
    matches = tuple(
        r
        for r in fuse_requirements.requirements
        if r.id.casefold() == limit.fuse_requirement_id.casefold()
    )
    rating = matches[0].fuse_interrupting if len(matches) == 1 else None
    peak = rating.clearing.peak if rating is not None and rating.clearing is not None else None
    if peak is None:
        return ElectricalCheck(
            id=check_id, status="FAIL", detail="Reviewed fuse clearing peak is required."
        )
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if peak.maximum_peak_current_a <= peak_limit.maximum_contact_peak_current_a
        else "FAIL",
        detail=(
            f"Fuse peak {peak.maximum_peak_current_a:g} A against contact limit "
            f"{peak_limit.maximum_contact_peak_current_a:g} A. Fuse: {peak.basis}. "
            f"Conditions: {peak.conditions_basis}. Contact: {peak_limit.basis}."
        ),
        observed=peak.maximum_peak_current_a,
        unit="A",
    )
