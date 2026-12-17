"""Reviewed resistance intervals for passive DC network screens."""

from collections.abc import Mapping
from fractions import Fraction

from .netlist_contract_models import ComponentContract
from .resistor_paths import resistance_decimal_ohms
from .resistor_tolerance_models import ResistorTolerance


def resistor_intervals(
    components: Mapping[str, ComponentContract],
    reviewed: Mapping[str, ResistorTolerance],
    refs: tuple[str, ...],
) -> dict[str, tuple[Fraction, Fraction]] | None:
    """Return intervals keyed by folded reference, requiring reviewed identity."""
    intervals: dict[str, tuple[Fraction, Fraction]] = {}
    for ref in refs:
        component, item = components.get(ref), reviewed.get(ref)
        value = resistance_decimal_ohms(component.value) if component is not None else None
        if component is None or value is None or item is None:
            return None
        if item.expected_part_id is not None and (
            component.part_id != item.expected_part_id
            or component.footprint != item.expected_footprint
        ):
            return None
        nominal = Fraction(value)
        loss = item.minimum_fractional_resistance_loss()
        intervals[ref] = (nominal * (1 - loss), nominal * (1 + loss))
    return intervals
