"""Conservative DC current bounds for passive resistor networks."""

from collections import Counter
from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .resistor_network_intervals import resistor_intervals
from .resistor_network_power import passive_internal_nodes
from .resistor_tolerance_models import ResistorTolerance


def resistor_current_upper_bounds(
    observed: NetlistContract,
    references: frozenset[str],
    tolerances: tuple[ResistorTolerance, ...],
    maximum_terminal_voltage_v: float,
    terminals: tuple[str, str],
    branches: tuple[tuple[str, ...], ...] = (),
) -> tuple[tuple[str, Fraction | None, bool], ...]:
    """Bound series current using minimum resistances, or full voltage per edge."""
    if not passive_internal_nodes(observed, references, terminals):
        return tuple((reference, None, False) for reference in sorted(references))
    components = casefolded_unique_index(observed.components)
    reviewed = {item.reference.casefold(): item for item in tolerances}
    voltage = Fraction(str(maximum_terminal_voltage_v))
    series: dict[str, Fraction] = {}
    counts = Counter(ref.casefold() for branch in branches for ref in branch)
    for branch in branches:
        refs = tuple(ref.casefold() for ref in branch)
        if any(counts[ref] != 1 for ref in refs):
            continue
        intervals = resistor_intervals(components, reviewed, refs)
        if intervals is None:
            continue
        minimum = sum((low for low, _ in intervals.values()), start=Fraction(0))
        if minimum > 0:
            series.update({ref: voltage / minimum for ref in refs})
    results: list[tuple[str, Fraction | None, bool]] = []
    for reference in sorted(references):
        ref = reference.casefold()
        intervals = resistor_intervals(components, reviewed, (ref,))
        item = reviewed.get(ref)
        if (
            intervals is None
            or intervals[ref][0] <= 0
            or item is None
            or item.allowable_current_a is None
        ):
            results.append((reference, None, False))
            continue
        upper = series.get(ref, voltage / intervals[ref][0])
        results.append((reference, upper, upper <= Fraction(str(item.allowable_current_a))))
    return tuple(results)
