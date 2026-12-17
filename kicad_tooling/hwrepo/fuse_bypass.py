"""Review low-resistance paths around a source-mapped fuse."""

from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_bypass_coverage import fuse_bypass_paths, unknown_resistive_bypass_paths
from .fuse_bypass_models import FuseBypassScreen
from .netlist_contract_models import NetlistContract
from .resistor_chain_coverage import incomplete_resistor_bridges
from .resistor_parallel_chains import parallel_chain_result, parallel_resistor_chains
from .resistor_parallel_paths import direct_parallel_resistance
from .resistor_tolerance import minimum_network_resistance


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
    if screen.include_parallel_chains:
        return parallel_fuse_chain_check(
            observed, requirement.nets, screen, frozenset({requirement.reference}), check_id
        )
    if screen.include_parallel_direct:
        return parallel_fuse_bypass_check(
            observed, requirement.nets, screen, frozenset({requirement.reference}), check_id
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


def parallel_fuse_bypass_check(
    observed: NetlistContract,
    nets: tuple[str, str],
    screen: FuseBypassScreen,
    excluded: frozenset[str],
    check_id: str,
) -> ElectricalCheck:
    """Compare direct fitted parallel bridges with the reviewed fuse limit."""
    equivalent, references, uncertain = direct_parallel_resistance(observed, nets, excluded)
    equivalent = minimum_network_resistance(equivalent, screen.parallel_tolerance_fraction)
    failed = equivalent is not None and equivalent <= Fraction(str(screen.maximum_resistance_ohm))
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if failed else "NOT_RUN" if uncertain else "PASS",
        detail=(
            f"Direct parallel bypass: {float(equivalent):g} ohm ({', '.join(references)})."
            if equivalent is not None
            else "No known direct resistor bridge."
        )
        + (f" Uncertain: {', '.join(uncertain)}." if uncertain else "")
        + f" Basis: {screen.basis}.",
    )


def parallel_fuse_chain_check(
    observed: NetlistContract,
    nets: tuple[str, str],
    screen: FuseBypassScreen,
    excluded: frozenset[str],
    check_id: str,
) -> ElectricalCheck:
    result = parallel_resistor_chains(observed, nets, screen.maximum_parts, excluded)
    status, detail = parallel_chain_result(
        result,
        screen.maximum_resistance_ohm,
        screen.parallel_tolerance_fraction,
        observed=observed,
        nets=nets,
        tolerances=screen.resistor_tolerances,
        maximum_terminal_voltage_v=screen.maximum_terminal_voltage_v,
    )
    return ElectricalCheck(id=check_id, status=status, detail=detail + f". Basis: {screen.basis}.")
