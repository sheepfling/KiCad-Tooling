"""Review low-resistance paths around a source-mapped fuse."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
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
    resistors = tuple(
        item
        for item in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True)
        if observed.component_symbols.get(item.reference) == "Device:R"
        and set(observed.component_pin_numbers.get(item.reference, ())) == {"1", "2"}
        and item.resistance_ohms <= screen.maximum_resistance_ohm
    )
    paths = tuple(
        low_resistance_chains(
            resistors,
            requirement.nets[0],
            requirement.nets[1],
            screen.maximum_parts,
            screen.maximum_resistance_ohm,
        )
    )
    description = "; ".join(
        f"{' → '.join(path.references)} ({path.resistance_ohms:g} ohm)" for path in paths
    )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if paths else "PASS",
        detail=(
            f"Possible fuse bypass: {description}. Basis: {screen.basis}."
            if paths
            else f"No fitted Device:R chain within the reviewed bounds. Basis: {screen.basis}."
        ),
    )
