"""Calculate a conservative equivalent using individually reviewed tolerances."""

from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .resistor_network_equivalent import resistor_network_equivalent
from .resistor_paths import resistance_decimal_ohms
from .resistor_tolerance_models import ResistorTolerance


def mapped_minimum_resistance(
    observed: NetlistContract,
    nets: tuple[str, str],
    branches: tuple[tuple[str, ...], ...],
    tolerances: tuple[ResistorTolerance, ...],
) -> Fraction | None:
    """Return None when any participating edge lacks reviewed tolerance evidence."""
    reviewed = {item.reference.casefold(): item for item in tolerances}
    limits = {ref: item.minimum_fractional_resistance_loss() for ref, item in reviewed.items()}
    components = casefolded_unique_index(observed.components)
    assignments = netlist_pin_net_assignments(observed)
    participating = {ref.casefold() for branch in branches for ref in branch}
    if not participating or participating != set(limits):
        return None
    edges: list[tuple[str, str, Fraction]] = []
    for ref in sorted(participating):
        component = components.get(ref)
        value = resistance_decimal_ohms(component.value) if component is not None else None
        first, second = (assignments.get(f"{ref}.{pin}", ()) for pin in (1, 2))
        if ref not in limits or value is None or len(first) != 1 or len(second) != 1:
            return None
        identity = reviewed[ref]
        if identity.expected_part_id is not None and (
            component is None
            or component.part_id != identity.expected_part_id
            or component.footprint != identity.expected_footprint
        ):
            return None
        edges.append((first[0], second[0], Fraction(value) * (1 - limits[ref])))
    return resistor_network_equivalent(tuple(edges), nets)
