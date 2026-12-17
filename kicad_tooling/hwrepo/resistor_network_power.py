"""Conservative power bounds for passive resistor branches."""

from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .resistor_paths import resistance_decimal_ohms
from .resistor_tolerance_models import ResistorTolerance


def resistor_power_upper_bounds(
    observed: NetlistContract,
    references: frozenset[str],
    tolerances: tuple[ResistorTolerance, ...],
    maximum_terminal_voltage_v: float,
) -> tuple[tuple[str, Fraction | None, bool], ...]:
    """Bound each passive resistor by the full terminal voltage squared over Rmin.

    This assumes a passive DC network with no other sources or driven internal
    nodes. Zero-ohm links have no finite bound in this conservative model.
    """
    components = casefolded_unique_index(observed.components)
    reviewed = {item.reference.casefold(): item for item in tolerances}
    voltage_squared = Fraction(str(maximum_terminal_voltage_v)) ** 2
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
        upper = voltage_squared / minimum
        results.append((reference, upper, upper <= Fraction(str(item.allowable_power_w))))
    return tuple(results)
