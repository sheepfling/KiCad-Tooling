"""Review low-resistance paths around a source-mapped fuse."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_bypass_coverage import unknown_resistive_bypass_paths
from .fuse_bypass_models import FuseBypassScreen
from .netlist_contract_models import NetlistContract
from .power_path_resistive_chains import low_resistance_chains
from .resistor_paths import direct_resistors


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
    if not description and unknown:
        paths = "; ".join(" → ".join(path) for path in unknown)
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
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
    resistors = tuple(
        item
        for item in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True)
        if observed.component_symbols.get(item.reference) == "Device:R"
        and set(observed.component_pin_numbers.get(item.reference, ())) == {"1", "2"}
        and item.resistance_ohms <= screen.maximum_resistance_ohm
    )
    paths = tuple(
        low_resistance_chains(
            resistors, nets[0], nets[1], screen.maximum_parts, screen.maximum_resistance_ohm
        )
    )
    return "; ".join(
        f"{' → '.join(path.references)} ({path.resistance_ohms:g} ohm)" for path in paths
    )
