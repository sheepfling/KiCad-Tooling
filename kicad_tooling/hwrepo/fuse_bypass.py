"""Review low-resistance paths around a source-mapped fuse."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_bypass_coverage import fuse_bypass_paths, unknown_resistive_bypass_paths
from .fuse_bypass_models import FuseBypassScreen
from .netlist_contract_models import NetlistContract
from .resistor_chain_coverage import incomplete_resistor_bridges


def fuse_bypass_check(
    requirement: ComponentPowerRatingRequirement,
    observed: NetlistContract,
    base: str,
    evidence_matches: bool,
) -> ElectricalCheck | None:
    rating = requirement.fuse_interrupting
    screen = rating.bypass if rating is not None else None
    if screen is None:
        return None
    check_id = f"{base}/fuse-resistive-bypass"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Fuse bypass was not reviewed because native identity or pins differ.",
        )
    description = resistive_fuse_bypass_description(observed, requirement.nets, screen)
    unknown = unknown_resistive_bypass_paths(
        observed, requirement.nets, screen.maximum_parts, screen.maximum_resistance_ohm
    )
    incomplete = incomplete_resistor_bridges(
        observed,
        requirement.nets,
        screen.maximum_parts,
        screen.maximum_resistance_ohm,
        frozenset({requirement.reference}),
    )
    if not description and incomplete:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail=f"Incomplete native bypass evidence: {', '.join(incomplete)}. Basis: {screen.basis}.",
        )
    if not description and unknown:
        paths = "; ".join(" → ".join(path) for path in unknown)
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail=f"Possible bypass with unknown resistance: {paths}. Basis: {screen.basis}.",
        )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if description else "PASS",
        detail=(
            f"Possible fuse bypass: {description}. Basis: {screen.basis}."
            if description
            else f"No fitted Device:R chain within the reviewed bounds. Basis: {screen.basis}."
        ),
    )


def resistive_fuse_bypass_description(
    observed: NetlistContract, nets: tuple[str, str], screen: FuseBypassScreen
) -> str:
    paths = fuse_bypass_paths(observed, nets, screen.maximum_parts, screen.maximum_resistance_ohm)
    return "; ".join(
        f"{' → '.join(path.references)} ({float(path.resistance):g} ohm)"
        for path in paths
        if path.resistance is not None
    )
