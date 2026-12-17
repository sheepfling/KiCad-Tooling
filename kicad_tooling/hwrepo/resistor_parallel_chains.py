"""Equivalent resistance of bounded, independent series branches."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .resistor_chain_coverage import incomplete_resistor_bridges
from .resistor_chain_paths import resistor_chain_paths
from .resistor_mapped_tolerance import mapped_minimum_resistance
from .resistor_network_current import resistor_current_upper_bounds
from .resistor_network_equivalent import resistor_network_equivalent
from .resistor_network_power import resistor_power_upper_bounds
from .resistor_network_voltage import resistor_voltage_upper_bounds
from .resistor_paths import resistance_decimal_ohms
from .resistor_search_limits import (
    MAX_RESISTOR_SEARCH_STEPS,
    ResistorSearchBudget,
    ResistorSearchLimitExceeded,
)
from .resistor_stress_reporting import resistor_stress_summary
from .resistor_tolerance import minimum_network_resistance
from .resistor_tolerance_models import ResistorTolerance


@dataclass(frozen=True, slots=True)
class ParallelChains:
    resistance: Fraction | None
    branches: tuple[tuple[str, ...], ...]
    unresolved: tuple[str, ...]
    shared_junctions: tuple[str, ...]
    network_unresolved: bool = False
    search_limit_reached: bool = False


def parallel_resistor_chains(
    observed: NetlistContract,
    nets: tuple[str, str],
    maximum_parts: int,
    excluded: frozenset[str],
) -> ParallelChains:
    """Combine only branches with disjoint internal nets and components.

    Shared junctions are solved as a bounded resistor network. Unknown or
    incomplete branches remain unresolved even when known edges can be solved.
    """
    assignments = netlist_pin_net_assignments(observed)
    budget = ResistorSearchBudget(MAX_RESISTOR_SEARCH_STEPS)
    try:
        paths = resistor_chain_paths(
            observed, nets, maximum_parts, None, excluded_references=excluded, budget=budget
        )
        unresolved = set(
            incomplete_resistor_bridges(
                observed, nets, maximum_parts, None, excluded, budget=budget
            )
        )
    except ResistorSearchLimitExceeded:
        return ParallelChains(None, (), (), (), search_limit_reached=True)
    branches: list[tuple[str, ...]] = []
    resistances: list[Fraction] = []
    used_refs: set[str] = set()
    used_nets: set[str] = set()
    shared: set[str] = set()
    for path in paths:
        if path.resistance is None:
            unresolved.update(path.references)
            continue
        current = nets[0]
        internal: set[str] = set()
        for ref in path.references:
            first = assignments[f"{ref}.1".casefold()][0]
            second = assignments[f"{ref}.2".casefold()][0]
            current = second if current == first else first
            if current != nets[1]:
                internal.add(current)
        folded = {ref.casefold() for ref in path.references}
        shared.update(used_nets & internal)
        shared.update(used_refs & folded)
        used_nets.update(internal)
        used_refs.update(folded)
        branches.append(path.references)
        resistances.append(path.resistance)
    equivalent = None
    network_unresolved = False
    if shared:
        edges: dict[str, tuple[str, str, Fraction]] = {}
        for path in paths:
            if path.resistance is None:
                continue
            for ref in path.references:
                first = assignments[f"{ref}.1".casefold()][0]
                second = assignments[f"{ref}.2".casefold()][0]
                # The path total cannot provide individual edge values.
                edges[ref.casefold()] = (first, second, Fraction(0))
        components = casefolded_unique_index(observed.components)
        for ref, (first, second, _) in tuple(edges.items()):
            value = resistance_decimal_ohms(components[ref].value)
            if value is None:
                network_unresolved = True
                break
            edges[ref] = (first, second, Fraction(value))
        if not network_unresolved:
            equivalent = resistor_network_equivalent(tuple(edges.values()), nets)
            network_unresolved = equivalent is None
    elif resistances:
        equivalent = (
            Fraction(0)
            if 0 in resistances
            else 1 / sum((1 / value for value in resistances), start=Fraction(0))
        )
    return ParallelChains(
        equivalent,
        tuple(branches),
        tuple(sorted(unresolved)),
        tuple(sorted(shared)),
        network_unresolved,
    )


def parallel_chain_result(
    result: ParallelChains,
    threshold: float,
    tolerance_fraction: float | None = None,
    *,
    observed: NetlistContract | None = None,
    nets: tuple[str, str] | None = None,
    tolerances: tuple[ResistorTolerance, ...] = (),
    maximum_terminal_voltage_v: float | None = None,
) -> tuple[Literal["PASS", "FAIL", "NOT_RUN"], str]:
    """Describe a bounded screen without claiming a shared network equivalent."""
    if result.search_limit_reached:
        return "NOT_RUN", "Bounded resistor graph search exceeded its work budget"
    if result.network_unresolved:
        return (
            "NOT_RUN",
            f"Shared resistor junctions require network review: {', '.join(result.shared_junctions)}",
        )
    resistance = minimum_network_resistance(result.resistance, tolerance_fraction)
    if tolerances:
        if observed is None or nets is None:
            return "NOT_RUN", "Individual tolerance evidence requires native network assignments"
        resistance = mapped_minimum_resistance(observed, nets, result.branches, tolerances)
        if resistance is None:
            return (
                "NOT_RUN",
                "Individual resistor tolerance coverage is incomplete or exceeds network limits",
            )
    detail = (
        f"Bounded parallel resistance {float(resistance):g} ohm "
        f"({'; '.join(' → '.join(branch) for branch in result.branches)})"
        if resistance is not None
        else "No known bounded resistor branches"
    )
    if resistance is not None and resistance <= Fraction(str(threshold)):
        return "FAIL", detail
    if maximum_terminal_voltage_v is None and any(
        item.allowable_voltage_v is not None
        or item.allowable_power_w is not None
        or item.allowable_current_a is not None
        for item in tolerances
    ):
        return "NOT_RUN", "Resistor stress allowances require a terminal voltage bound"
    if maximum_terminal_voltage_v is not None and (observed is None or nets is None):
        return "NOT_RUN", "Resistor power bounds require native terminal assignments"
    stress_details: list[str] = []
    if maximum_terminal_voltage_v is not None and observed is not None and nets is not None:
        references = frozenset(ref for branch in result.branches for ref in branch)
        if any(item.allowable_current_a is not None for item in tolerances):
            current_bounds = resistor_current_upper_bounds(
                observed,
                references,
                tolerances,
                maximum_terminal_voltage_v,
                nets,
                result.branches if not result.shared_junctions else (),
            )
            stress_details.append(
                resistor_stress_summary(current_bounds, tolerances, quantity="current")
            )
            current_uncertain = tuple(ref for ref, _, within in current_bounds if not within)
            if current_uncertain:
                return (
                    "NOT_RUN",
                    detail
                    + f"; resistor current bounds need review: {', '.join(current_uncertain)}"
                    + "; "
                    + "; ".join(stress_details),
                )
        if any(item.allowable_voltage_v is not None for item in tolerances):
            voltage_bounds = resistor_voltage_upper_bounds(
                observed,
                references,
                tolerances,
                maximum_terminal_voltage_v,
                nets,
                result.branches if not result.shared_junctions else (),
            )
            stress_details.append(
                resistor_stress_summary(voltage_bounds, tolerances, quantity="voltage")
            )
            voltage_uncertain = tuple(ref for ref, _, within in voltage_bounds if not within)
            if voltage_uncertain:
                return (
                    "NOT_RUN",
                    detail
                    + f"; resistor voltage bounds need review: {', '.join(voltage_uncertain)}"
                    + "; "
                    + "; ".join(stress_details),
                )
        if any(item.allowable_power_w is not None for item in tolerances) or not any(
            item.allowable_voltage_v is not None or item.allowable_current_a is not None
            for item in tolerances
        ):
            bounds = resistor_power_upper_bounds(
                observed,
                references,
                tolerances,
                maximum_terminal_voltage_v,
                nets,
                result.branches if not result.shared_junctions else (),
            )
            stress_details.append(resistor_stress_summary(bounds, tolerances, quantity="power"))
            uncertain = tuple(ref for ref, _, within in bounds if not within)
            if uncertain:
                return (
                    "NOT_RUN",
                    detail
                    + f"; conservative resistor power bounds need review: {', '.join(uncertain)}"
                    + "; "
                    + "; ".join(stress_details),
                )
    if stress_details:
        detail += "; " + "; ".join(stress_details)
    if result.unresolved:
        return "NOT_RUN", detail + f"; unresolved: {', '.join(result.unresolved)}"
    return "PASS", detail
