"""Conservative working-voltage bounds for passive resistor branches."""

from collections import Counter
from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .resistor_network_intervals import resistor_intervals
from .resistor_network_power import passive_internal_nodes
from .resistor_tolerance_models import ResistorTolerance


def resistor_voltage_upper_bounds(
    observed: NetlistContract,
    references: frozenset[str],
    tolerances: tuple[ResistorTolerance, ...],
    maximum_terminal_voltage_v: float,
    terminals: tuple[str, str],
    branches: tuple[tuple[str, ...], ...] = (),
) -> tuple[tuple[str, Fraction | None, bool], ...]:
    """Bound DC voltage using series ratios or the full voltage for shared nets."""
    if not passive_internal_nodes(observed, references, terminals):
        return tuple((reference, None, False) for reference in sorted(references))
    components = casefolded_unique_index(observed.components)
    reviewed = {item.reference.casefold(): item for item in tolerances}
    voltage = Fraction(str(maximum_terminal_voltage_v))
    counts = Counter(ref.casefold() for branch in branches for ref in branch)
    series: dict[str, Fraction] = {}
    for branch in branches:
        refs = tuple(ref.casefold() for ref in branch)
        if any(counts[ref] != 1 for ref in refs):
            continue
        intervals = resistor_intervals(components, reviewed, refs)
        if intervals is None or any(low <= 0 for low, _ in intervals.values()):
            continue
        for ref, (_, high) in intervals.items():
            other = sum((intervals[key][0] for key in refs if key != ref), start=Fraction(0))
            series[ref] = voltage * high / (high + other)
    results: list[tuple[str, Fraction | None, bool]] = []
    for reference in sorted(references):
        ref = reference.casefold()
        intervals = resistor_intervals(components, reviewed, (ref,))
        item = reviewed.get(ref)
        if (
            intervals is None
            or intervals[ref][0] <= 0
            or item is None
            or item.allowable_voltage_v is None
        ):
            results.append((reference, None, False))
            continue
        upper = series.get(ref, voltage)
        results.append((reference, upper, upper <= Fraction(str(item.allowable_voltage_v))))
    return tuple(results)
