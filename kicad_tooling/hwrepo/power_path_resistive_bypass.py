"""Bounded recognition of low-resistance bridges across an authored power path."""

from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathRequirement
from .power_path_resistive_chains import low_resistance_chains
from .power_path_topology import mapped_power_spans
from .resistor_paths import direct_resistors


def low_resistance_bypass_issues(
    path: PowerPathRequirement, observed: NetlistContract
) -> list[str]:
    """Review direct fitted Device:R bridges of at most one ohm when requested."""
    if not path.review_low_resistance_bypass:
        return []
    spans = {frozenset(pair) for pair in mapped_power_spans(path)}
    excluded = {
        reference.casefold()
        for reference in (
            path.start.reference,
            path.end.reference,
            *(element.reference for element in path.elements),
        )
    }
    explicitly_forbidden = {reference.casefold() for reference in path.forbidden_bypass_references}
    eligible = tuple(
        resistor
        for resistor in direct_resistors(
            observed, include_zero_ohm=True, include_device_r_symbol=True
        )
        if resistor.reference.casefold() not in excluded
        and observed.component_symbols.get(resistor.reference) == "Device:R"
        and set(observed.component_pin_numbers.get(resistor.reference, ())) == {"1", "2"}
        and resistor.resistance_ohms <= path.low_resistance_bypass_max_ohms
    )
    issues: list[str] = []
    for first, second in sorted(tuple(sorted(span)) for span in spans):
        for chain in low_resistance_chains(
            eligible,
            first,
            second,
            path.low_resistance_bypass_max_parts,
            path.low_resistance_bypass_max_ohms,
        ):
            if len(chain.references) == 1:
                if chain.references[0].casefold() in explicitly_forbidden:
                    continue
                issues.append(
                    f"{chain.references[0]} is a {chain.resistance_ohms:g} ohm resistor "
                    f"across {first} and {second}; review possible series-path bypass"
                )
            else:
                issues.append(
                    f"{' → '.join(chain.references)} is a {chain.resistance_ohms:g} ohm resistor chain "
                    f"across {first} and {second}; review possible series-path bypass"
                )
    return issues
