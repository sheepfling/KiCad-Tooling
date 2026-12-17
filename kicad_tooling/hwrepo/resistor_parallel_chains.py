"""Equivalent resistance of bounded, independent series branches."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .resistor_chain_coverage import incomplete_resistor_bridges
from .resistor_chain_paths import resistor_chain_paths


@dataclass(frozen=True, slots=True)
class ParallelChains:
    resistance: Fraction | None
    branches: tuple[tuple[str, ...], ...]
    unresolved: tuple[str, ...]
    shared_junctions: tuple[str, ...]


def parallel_resistor_chains(
    observed: NetlistContract,
    nets: tuple[str, str],
    maximum_parts: int,
    excluded: frozenset[str],
) -> ParallelChains:
    """Combine only branches with disjoint internal nets and components.

    A shared junction can create overlapping paths. Such paths cannot be
    combined as independent resistors. Unknown or incomplete branches remain
    unresolved even when the known branches have a calculable equivalent.
    """
    assignments = netlist_pin_net_assignments(observed)
    paths = resistor_chain_paths(observed, nets, maximum_parts, None, excluded_references=excluded)
    unresolved = set(incomplete_resistor_bridges(observed, nets, maximum_parts, None, excluded))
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
    if resistances and not shared:
        equivalent = (
            Fraction(0)
            if 0 in resistances
            else 1 / sum((1 / value for value in resistances), start=Fraction(0))
        )
    return ParallelChains(
        equivalent, tuple(branches), tuple(sorted(unresolved)), tuple(sorted(shared))
    )


def parallel_chain_result(
    result: ParallelChains, threshold: float
) -> tuple[Literal["PASS", "FAIL", "NOT_RUN"], str]:
    """Describe a bounded screen without claiming a shared network equivalent."""
    if result.shared_junctions:
        return (
            "NOT_RUN",
            f"Shared resistor junctions require network review: {', '.join(result.shared_junctions)}",
        )
    detail = (
        f"Bounded parallel resistance {float(result.resistance):g} ohm "
        f"({'; '.join(' → '.join(branch) for branch in result.branches)})"
        if result.resistance is not None
        else "No known bounded resistor branches"
    )
    if result.resistance is not None and result.resistance <= Fraction(str(threshold)):
        return "FAIL", detail
    if result.unresolved:
        return "NOT_RUN", detail + f"; unresolved: {', '.join(result.unresolved)}"
    return "PASS", detail
