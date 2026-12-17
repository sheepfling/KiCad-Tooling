"""Conservative power bounds for passive resistor branches."""

from collections import Counter
from collections.abc import Mapping
from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .resistor_paths import resistance_decimal_ohms
from .resistor_tolerance_models import ResistorTolerance


def resistor_power_upper_bounds(
    observed: NetlistContract,
    references: frozenset[str],
    tolerances: tuple[ResistorTolerance, ...],
    maximum_terminal_voltage_v: float,
    terminals: tuple[str, str],
    branches: tuple[tuple[str, ...], ...] = (),
) -> tuple[tuple[str, Fraction | None, bool], ...]:
    """Bound passive resistor power using independent series paths where proven.

    This assumes a passive DC network with no other sources or driven internal
    nodes. Zero-ohm links have no finite bound in this conservative model.
    """
    if not passive_internal_nodes(observed, references, terminals):
        return tuple((reference, None, False) for reference in sorted(references))
    components = casefolded_unique_index(observed.components)
    reviewed = {item.reference.casefold(): item for item in tolerances}
    voltage_squared = Fraction(str(maximum_terminal_voltage_v)) ** 2
    series_bounds = independent_series_power_bounds(components, reviewed, branches, voltage_squared)
    results: list[tuple[str, Fraction | None, bool]] = []
    for reference in sorted(references):
        ref = reference.casefold()
        item = reviewed.get(ref)
        component = components.get(ref)
        value = resistance_decimal_ohms(component.value) if component is not None else None
        if (
            item is None
            or component is None
            or value is None
            or item.allowable_power_w is None
            or (
                item.expected_part_id is not None
                and (
                    component.part_id != item.expected_part_id
                    or component.footprint != item.expected_footprint
                )
            )
        ):
            results.append((reference, None, False))
            continue
        minimum = Fraction(value) * (1 - item.minimum_fractional_resistance_loss())
        if minimum <= 0:
            results.append((reference, None, False))
            continue
        upper = series_bounds.get(ref, voltage_squared / minimum)
        results.append((reference, upper, upper <= Fraction(str(item.allowable_power_w))))
    return tuple(results)


def passive_internal_nodes(
    observed: NetlistContract, references: frozenset[str], terminals: tuple[str, str]
) -> bool:
    """Require internal nets to contain only the reviewed resistor terminals."""
    pins = {f"{ref.casefold()}.{pin}" for ref in references for pin in (1, 2)}
    assignments = netlist_pin_net_assignments(observed)
    internal = {net for pin in pins for net in assignments.get(pin, ()) if net not in terminals}
    return all(pin in pins for pin, nets in assignments.items() if internal.intersection(nets))


def independent_series_power_bounds(
    components: Mapping[str, ComponentContract],
    reviewed: Mapping[str, ResistorTolerance],
    branches: tuple[tuple[str, ...], ...],
    voltage_squared: Fraction,
) -> dict[str, Fraction]:
    """Maximize each resistor's DC power in independent series branches.

    For R in series with S, power is V²R/(R+S)². Its maximum occurs
    at R=S or the nearest interval endpoint, with all other resistors at
    their minimum. Overlapping branches use the conservative full-voltage bound.
    """
    counts = Counter(ref.casefold() for branch in branches for ref in branch)
    bounds: dict[str, Fraction] = {}
    for branch in branches:
        refs = tuple(ref.casefold() for ref in branch)
        if any(counts[ref] != 1 for ref in refs):
            continue
        intervals: dict[str, tuple[Fraction, Fraction]] = {}
        for ref in refs:
            component, item = components.get(ref), reviewed.get(ref)
            value = resistance_decimal_ohms(component.value) if component is not None else None
            if value is None or item is None:
                break
            nominal = Fraction(value)
            loss = item.minimum_fractional_resistance_loss()
            intervals[ref] = (nominal * (1 - loss), nominal * (1 + loss))
        if len(intervals) != len(refs):
            continue
        for ref, (low, high) in intervals.items():
            if low <= 0:
                continue
            other = sum((intervals[key][0] for key in refs if key != ref), start=Fraction(0))
            peak = min(max(other, low), high)
            bounds[ref] = voltage_squared * peak / (peak + other) ** 2
    return bounds
