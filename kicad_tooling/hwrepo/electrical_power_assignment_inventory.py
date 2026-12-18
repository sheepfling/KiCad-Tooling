"""Exact endpoint assignments for electrical contract consistency checks."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)


@dataclass(frozen=True, slots=True)
class ExactPinNetAssignment:
    """One authored exact pin/net relationship, keyed by normalized pin."""

    pin: str
    net: str


@dataclass(frozen=True, slots=True)
class OptionalSourceGroupNetAssignment:
    """One alternative power-source group and its required net."""

    group: PowerSourceGroupRequirement
    net: str


def power_connectivity_endpoint_assignments(
    power: PowerConnectivityAnalysis,
) -> tuple[
    Mapping[str, ExactPinNetAssignment],
    tuple[OptionalSourceGroupNetAssignment, ...],
]:
    mandatory_rows: list[ExactPinNetAssignment] = []
    optional_groups: list[OptionalSourceGroupNetAssignment] = []
    for rail in power.rails:
        for group in rail.source_groups:
            if group.selection == "all":
                for endpoint in group.endpoints:
                    mandatory_rows.extend(
                        ExactPinNetAssignment(pin=pin, net=rail.net) for pin in endpoint.pins
                    )
            else:
                optional_groups.append(OptionalSourceGroupNetAssignment(group=group, net=rail.net))
        for load in rail.loads:
            for endpoint in load.endpoints:
                mandatory_rows.extend(
                    ExactPinNetAssignment(pin=pin, net=rail.net) for pin in endpoint.pins
                )
    mandatory_nets = {assignment.pin.casefold(): assignment for assignment in mandatory_rows}
    return MappingProxyType(mandatory_nets), tuple(optional_groups)


def with_endpoint_assignments(
    assignments: Mapping[str, ExactPinNetAssignment],
    endpoint: PowerPinEndpointRequirement,
    net: str,
) -> Mapping[str, ExactPinNetAssignment]:
    """Return immutable exact assignments for one any-source alternative."""
    combined = dict(assignments)
    combined.update(
        {pin.casefold(): ExactPinNetAssignment(pin=pin, net=net) for pin in endpoint.pins}
    )
    return MappingProxyType(combined)
