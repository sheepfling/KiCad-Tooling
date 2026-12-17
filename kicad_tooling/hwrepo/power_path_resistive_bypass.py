"""Bounded recognition of low-resistance bridges across an authored power path."""

from fractions import Fraction

from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathRequirement
from .power_path_topology import mapped_power_spans
from .resistor_chain_coverage import incomplete_resistor_bridges
from .resistor_chain_paths import resistor_chain_paths
from .resistor_parallel_chains import parallel_chain_result, parallel_resistor_chains
from .resistor_parallel_paths import direct_parallel_resistance
from .resistor_tolerance import minimum_network_resistance


def low_resistance_bypass_issues(
    path: PowerPathRequirement, observed: NetlistContract
) -> list[str]:
    """Review fitted Device:R bridges within the authored bounds when requested."""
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
    issues: list[str] = []
    if path.low_resistance_bypass_parallel_chains:
        for first, second in sorted(tuple(sorted(span)) for span in spans):
            result = parallel_resistor_chains(
                observed, (first, second), path.low_resistance_bypass_max_parts, frozenset(excluded)
            )
            if (
                result.branches
                and not result.shared_junctions
                and not result.unresolved
                and all(
                    ref.casefold() in explicitly_forbidden
                    for branch in result.branches
                    for ref in branch
                )
            ):
                continue
            status, detail = parallel_chain_result(
                result,
                path.low_resistance_bypass_max_ohms,
                path.low_resistance_bypass_tolerance_fraction,
                observed=observed,
                nets=(first, second),
                tolerances=path.low_resistance_bypass_resistor_tolerances,
                maximum_terminal_voltage_v=path.low_resistance_bypass_max_terminal_voltage_v,
            )
            if status != "PASS":
                issues.append(
                    f"{detail} across {first} and {second}; review possible series-path bypass"
                )
        return issues
    if path.low_resistance_bypass_parallel_direct:
        for first, second in sorted(tuple(sorted(span)) for span in spans):
            equivalent, references, uncertain = direct_parallel_resistance(
                observed, (first, second), frozenset(excluded)
            )
            equivalent = minimum_network_resistance(
                equivalent, path.low_resistance_bypass_tolerance_fraction
            )
            if (
                references
                and not uncertain
                and all(ref.casefold() in explicitly_forbidden for ref in references)
            ):
                continue
            if equivalent is not None and equivalent <= Fraction(
                str(path.low_resistance_bypass_max_ohms)
            ):
                issues.append(
                    f"{', '.join(references)} form a {float(equivalent):g} ohm direct parallel bridge "
                    f"across {first} and {second}; review possible series-path bypass"
                )
            elif uncertain:
                issues.append(
                    f"Incomplete direct parallel bypass evidence for {', '.join(uncertain)} across {first} and {second}"
                )
        return issues
    for first, second in sorted(tuple(sorted(span)) for span in spans):
        incomplete = incomplete_resistor_bridges(
            observed,
            (first, second),
            path.low_resistance_bypass_max_parts,
            path.low_resistance_bypass_max_ohms,
            frozenset(excluded | explicitly_forbidden),
        )
        if incomplete:
            issues.append(
                f"Incomplete native resistor evidence for {', '.join(incomplete)} across "
                f"{first} and {second}; review possible series-path bypass"
            )
        for chain in resistor_chain_paths(
            observed,
            (first, second),
            path.low_resistance_bypass_max_parts,
            path.low_resistance_bypass_max_ohms,
            excluded_references=frozenset(excluded),
        ):
            if chain.resistance is None:
                issues.append(
                    f"{' → '.join(chain.references)} has unknown resistance across "
                    f"{first} and {second}; review possible series-path bypass"
                )
                continue
            resistance = float(chain.resistance)
            if len(chain.references) == 1:
                if chain.references[0].casefold() in explicitly_forbidden:
                    continue
                issues.append(
                    f"{chain.references[0]} is a {resistance:g} ohm resistor "
                    f"across {first} and {second}; review possible series-path bypass"
                )
            else:
                issues.append(
                    f"{' → '.join(chain.references)} is a {resistance:g} ohm resistor chain "
                    f"across {first} and {second}; review possible series-path bypass"
                )
    return issues
