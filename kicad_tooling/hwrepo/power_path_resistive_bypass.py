"""Bounded recognition of low-resistance bridges across an authored power path."""

from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathRequirement
from .resistor_paths import direct_resistors


def low_resistance_bypass_issues(
    path: PowerPathRequirement, observed: NetlistContract
) -> list[str]:
    """Review direct fitted Device:R bridges of at most one ohm when requested."""
    if not path.review_low_resistance_bypass:
        return []
    spans = {
        frozenset((path.start.net, path.end.net)),
        *(frozenset((element.side_a_net, element.side_b_net)) for element in path.elements),
    }
    excluded = {
        reference.casefold()
        for reference in (
            path.start.reference,
            path.end.reference,
            *(element.reference for element in path.elements),
            *path.forbidden_bypass_references,
        )
    }
    issues: list[str] = []
    for resistor in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True):
        if (
            resistor.reference.casefold() in excluded
            or observed.component_symbols.get(resistor.reference) != "Device:R"
            or set(observed.component_pin_numbers.get(resistor.reference, ())) != {"1", "2"}
            or resistor.resistance_ohms > 1.0
            or frozenset((resistor.first_net, resistor.second_net)) not in spans
        ):
            continue
        issues.append(
            f"{resistor.reference} is a {resistor.resistance_ohms:g} ohm resistor "
            f"across {resistor.first_net} and {resistor.second_net}; review possible series-path bypass"
        )
    return issues
