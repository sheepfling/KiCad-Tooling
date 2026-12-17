"""Screen a mapped upstream fuse for bounded resistive bypass paths."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_bypass import (
    parallel_fuse_bypass_check,
    parallel_fuse_chain_check,
    resistive_fuse_bypass_description,
)
from .fuse_bypass_coverage import unknown_resistive_bypass_paths
from .fuse_selectivity import fuse_selectivity_checks
from .netlist_contract_models import NetlistContract
from .resistor_chain_coverage import incomplete_resistor_bridges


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
    if rating.bypass.include_parallel_chains:
        return parallel_fuse_chain_check(
            observed,
            rating.selectivity.upstream_nets,
            rating.bypass,
            frozenset({rating.selectivity.upstream_reference}),
            check_id,
        )
    if rating.bypass.include_parallel_direct:
        return parallel_fuse_bypass_check(
            observed,
            rating.selectivity.upstream_nets,
            rating.bypass,
            frozenset({rating.selectivity.upstream_reference}),
            check_id,
        )
    description = resistive_fuse_bypass_description(
        observed, rating.selectivity.upstream_nets, rating.bypass
    )
    unknown = unknown_resistive_bypass_paths(
        observed,
        rating.selectivity.upstream_nets,
        rating.bypass.maximum_parts,
        rating.bypass.maximum_resistance_ohm,
    )
    incomplete = incomplete_resistor_bridges(
        observed,
        rating.selectivity.upstream_nets,
        rating.bypass.maximum_parts,
        rating.bypass.maximum_resistance_ohm,
        frozenset({rating.selectivity.upstream_reference}),
    )
    if not description and incomplete:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail=f"Incomplete native upstream bypass evidence: {', '.join(incomplete)}. "
            f"Basis: {rating.bypass.basis}.",
        )
    if not description and unknown:
        paths = "; ".join(" → ".join(path) for path in unknown)
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail=f"Possible upstream bypass with unknown resistance: {paths}. Basis: {rating.bypass.basis}.",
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
