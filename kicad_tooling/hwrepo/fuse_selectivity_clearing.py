"""Reconcile selectivity bounds with a reviewed downstream clearing contract."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_clearing import fuse_clearing_checks


def selectivity_clearing_check(
    requirement: ComponentPowerRatingRequirement, base: str, applicable: bool
) -> ElectricalCheck | None:
    """Check the common fault range and bound without assuming missing contracts."""
    rating = requirement.fuse_interrupting
    if rating is None or rating.selectivity is None or rating.clearing is None:
        return None
    id_ = f"{base}/fuse-selectivity-clearing-consistency"
    if not applicable:
        return ElectricalCheck(
            id=id_, status="NOT_APPLICABLE", detail="Fuse path or scope differs."
        )
    spec, clearing = rating.selectivity, rating.clearing
    checks = fuse_clearing_checks(requirement, base, True)
    required = ("fuse-clearing-scope", "fuse-clearing-withstand")
    if clearing.curve_intervals:
        required += ("fuse-clearing-curve-coverage", "fuse-clearing-curve-bound")
    statuses = {check.id: check.status for check in checks}
    if any(statuses.get(f"{base}/{name}") != "PASS" for name in required):
        return ElectricalCheck(
            id=id_, status="FAIL", detail="Downstream clearing evidence is incomplete or failed."
        )
    covered = (
        clearing.minimum_fault_current_a <= spec.minimum_fault_current_a
        and spec.maximum_fault_current_a <= clearing.maximum_fault_current_a
    )
    consistent = clearing.maximum_total_clearing_a2s <= spec.maximum_downstream_total_a2s
    return ElectricalCheck(
        id=id_,
        status="PASS" if covered and consistent else "FAIL",
        detail=(
            f"Downstream clearing range {clearing.minimum_fault_current_a:g}–"
            f"{clearing.maximum_fault_current_a:g} A must cover selectivity range "
            f"{spec.minimum_fault_current_a:g}–{spec.maximum_fault_current_a:g} A. "
            f"Clearing bound {clearing.maximum_total_clearing_a2s:g} A²s must not exceed "
            f"selectivity bound {spec.maximum_downstream_total_a2s:g} A²s."
        ),
    )
