"""Validate the authored ordering and topology of a capacitor series stack."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .capacitor_series_models import SeriesCapacitorSharing
from .capacitor_symbols import is_capacitor_symbol

if TYPE_CHECKING:
    from .component_rating_models import ComponentVoltageRatingRequirement


def validate_series_sharing(
    requirements: tuple[ComponentVoltageRatingRequirement, ...],
    groups: tuple[SeriesCapacitorSharing, ...],
) -> None:
    """Require an unambiguous ordered chain of declared capacitor requirements."""
    if len({group.id.casefold() for group in groups}) != len(groups):
        raise ValueError("Series sharing group IDs must be unique")
    by_id = {item.id.casefold(): item for item in requirements}
    for group in groups:
        if {item.reference.casefold() for item in group.dc_balancing} & {
            item.reference.casefold() for item in requirements
        }:
            raise ValueError("Balancing resistors cannot reuse capacitor references")
        nets: list[str] = []
        for member in group.members:
            requirement = by_id.get(member.requirement_id.casefold())
            if requirement is None or not is_capacitor_symbol(requirement.expected_symbol):
                raise ValueError(
                    "Series sharing members must reference declared capacitor requirements"
                )
            if (
                group.discharge_basis is not None
                and requirement.allowable_reverse_voltage_v is None
            ):
                raise ValueError(
                    "Discharge review requires a reverse-voltage allowance for every member"
                )
            start, end = requirement.nets
            if group.dc_balancing:
                resistor = next(
                    item
                    for item in group.dc_balancing
                    if item.requirement_id.casefold() == member.requirement_id.casefold()
                )
                if set(resistor.nets) != {start, end}:
                    raise ValueError("Balancing resistor must span its capacitor's exact nets")
            if start == end or (nets and nets[-1] != start):
                raise ValueError("Series sharing members must form an ordered net chain")
            if not nets:
                nets.append(start)
            nets.append(end)
        if len(set(nets)) != len(nets):
            raise ValueError("Series sharing chain nets must be unique")
