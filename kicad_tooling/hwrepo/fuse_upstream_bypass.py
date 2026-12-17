"""Screen a mapped upstream fuse for bounded resistive bypass paths."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_bypass import resistive_fuse_bypass_description
from .fuse_selectivity import fuse_selectivity_checks
from .netlist_contract_models import NetlistContract


def upstream_fuse_bypass_check(
    requirement: ComponentPowerRatingRequirement,
    observed: NetlistContract,
    base: str,
    evidence_matches: bool,
) -> ElectricalCheck | None:
    rating = requirement.fuse_interrupting
    if rating is None or rating.bypass is None or rating.selectivity is None:
        return None
    check_id = f"{base}/upstream-fuse-resistive-bypass"
    path = fuse_selectivity_checks(requirement, observed, base, evidence_matches)[0]
    if path.status != "PASS":
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Upstream bypass was not reviewed because the mapped fuse path differs.",
        )
    description = resistive_fuse_bypass_description(
        observed, rating.selectivity.upstream_nets, rating.bypass
    )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if description else "PASS",
        detail=(
            f"Possible upstream fuse bypass: {description}. Basis: {rating.bypass.basis}."
            if description
            else f"No fitted Device:R chain across the upstream fuse within reviewed bounds. "
            f"Basis: {rating.bypass.basis}."
        ),
    )
