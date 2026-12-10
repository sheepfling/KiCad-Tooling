"""Source-bound scans for comparable connector peer pins."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_identity import (
    connector_candidate_references,
    native_pin_metadata_is_missing,
    partition_peer_assignments,
)
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import (
    netlist_observed_pin_numbers_by_reference,
    netlist_pin_function_index,
    netlist_pin_net_index,
)


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinAssignmentOutlier:
    symbol: str
    pin_number: str
    assignments: Mapping[str, tuple[str, ...]]
    outlier_pins: tuple[str, ...]
    peer_assignment_group: str | None = None
    peer_assignment_basis: tuple[str, ...] = ()
    peer_identity_basis: Literal["exact_symbol", "part_id"] = "exact_symbol"
    peer_identity: str = ""
    peer_symbols: tuple[str, ...] = ()
    common_anchor_pin_numbers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "assignments",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.assignments.items()}),
        )


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinAssignmentDivergence:
    symbol: str
    pin_number: str
    assignments: Mapping[str, tuple[str, ...]]
    missing_function_pins: tuple[str, ...]
    peer_assignment_group: str | None = None
    peer_assignment_basis: tuple[str, ...] = ()
    peer_identity_basis: Literal["exact_symbol", "part_id"] = "exact_symbol"
    peer_identity: str = ""
    peer_symbols: tuple[str, ...] = ()
    common_anchor_pin_numbers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "assignments",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.assignments.items()}),
        )


@dataclass(frozen=True, slots=True)
class ConnectorPartIdPeerPinGroup:
    part_id: str
    pin_number: str
    pin_function: str
    pin_electrical_type: str
    assignments: Mapping[str, tuple[str, ...]]
    symbols: tuple[str, ...]
    peer_assignment_group: str | None = None
    peer_assignment_basis: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "assignments",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.assignments.items()}),
        )


@dataclass(frozen=True, slots=True)
class ConnectorPartIdPeerPinCandidatePin:
    """Native pin facts needed to replay a PART_ID candidate group."""

    number: str
    function: str | None
    electrical_type: str | None
    assignments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConnectorPartIdPeerPinCandidateMember:
    """Source identity and pin inventory for one member of a candidate group."""

    reference: str
    part_id: str
    value: str
    footprint: str
    symbol: str
    pin_numbers: tuple[str, ...]
    observed_pin_numbers: tuple[str, ...]
    pins: tuple[ConnectorPartIdPeerPinCandidatePin, ...]
    peer_assignment_group: str | None
    peer_assignment_basis: str | None


@dataclass(frozen=True, slots=True)
class ConnectorPartIdPeerPinCandidateSource:
    """All native facts selected for one cross-symbol PART_ID comparison."""

    part_id: str
    members: tuple[ConnectorPartIdPeerPinCandidateMember, ...]


@dataclass(frozen=True, slots=True)
class ConnectorPartIdPeerPinScan:
    candidate_group_count: int
    incomplete_component_identity_group_count: int
    incomplete_pin_inventory_group_count: int
    incomplete_pin_metadata_group_count: int
    differing_pin_metadata_group_count: int
    eligible_peer_group_count: int
    incomplete_pin_inventory_references: tuple[str, ...]
    pin_groups: tuple[ConnectorPartIdPeerPinGroup, ...]
    candidate_sources: tuple[ConnectorPartIdPeerPinCandidateSource, ...]


def unique_peer_pin_majority(
    assignments: Mapping[str, tuple[str, ...]],
) -> tuple[str, ...] | None:
    counts: dict[tuple[str, ...], int] = {}
    for signature in assignments.values():
        counts[signature] = counts.get(signature, 0) + 1
    highest_count = max(counts.values(), default=0)
    leaders = tuple(signature for signature, count in counts.items() if count == highest_count)
    if highest_count < 2 or highest_count == len(assignments) or len(leaders) != 1:
        return None
    return leaders[0]


def _capture_part_id_candidate_source(
    *,
    part_id: str,
    references: tuple[str, ...],
    components: Mapping[str, ComponentContract],
    symbols: Mapping[str, str],
    observed: NetlistContract,
    pin_functions: Mapping[str, str],
    pin_types: Mapping[str, str],
    pin_net_index: Mapping[str, AbstractSet[str]],
    observed_pin_numbers: Mapping[str, AbstractSet[str]],
    peer_assignment_groups: ConnectorComparisonScopes | None,
) -> ConnectorPartIdPeerPinCandidateSource:
    """Retain every selected candidate fact before applying its eligibility gates."""
    scopes = {
        reference.casefold(): scope for reference, scope in (peer_assignment_groups or {}).items()
    }
    members: list[ConnectorPartIdPeerPinCandidateMember] = []
    for reference in references:
        reference_key = reference.casefold()
        component = components[reference_key]
        raw_pin_numbers = tuple(
            sorted(
                (
                    number
                    for candidate, numbers in observed.component_pin_numbers.items()
                    if candidate.casefold() == reference_key
                    for number in numbers
                ),
                key=lambda item: (item.casefold(), item),
            )
        )
        pins = tuple(
            ConnectorPartIdPeerPinCandidatePin(
                number=number,
                function=pin_functions.get(f"{reference}.{number}".casefold()),
                electrical_type=pin_types.get(f"{reference}.{number}".casefold()),
                assignments=tuple(
                    sorted(
                        pin_net_index.get(f"{reference}.{number}".casefold(), ()),
                        key=lambda item: (item.casefold(), item),
                    )
                ),
            )
            for number in sorted(raw_pin_numbers, key=lambda item: (item.casefold(), item))
        )
        scope = scopes.get(reference_key)
        members.append(
            ConnectorPartIdPeerPinCandidateMember(
                reference=reference,
                part_id=component.part_id or "",
                value=component.value,
                footprint=component.footprint,
                symbol=symbols[reference_key],
                pin_numbers=raw_pin_numbers,
                observed_pin_numbers=tuple(sorted(observed_pin_numbers.get(reference_key, ()))),
                pins=pins,
                peer_assignment_group=None if scope is None else scope.group,
                peer_assignment_basis=None if scope is None else scope.basis,
            )
        )
    return ConnectorPartIdPeerPinCandidateSource(part_id=part_id, members=tuple(members))


def scan_connector_part_id_peer_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> ConnectorPartIdPeerPinScan:
    """Compare connector aliases only after exact source identity and pin metadata match."""
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    components = {
        reference.casefold(): component for reference, component in observed.components.items()
    }
    symbols = {
        reference.casefold(): symbol for reference, symbol in observed.component_symbols.items()
    }
    references_by_part_id: dict[str, list[str]] = {}
    part_ids: dict[str, set[str]] = {}
    for reference, component in observed.components.items():
        reference_key = reference.casefold()
        if (
            reference_key not in connector_references
            or reference_key in unpopulated
            or reference_key not in symbols
            or component.part_id is None
            or not component.part_id.strip()
        ):
            continue
        part_id = component.part_id.strip()
        part_key = part_id.casefold()
        references_by_part_id.setdefault(part_key, []).append(reference)
        part_ids.setdefault(part_key, set()).add(part_id)

    candidate_groups: list[tuple[str, str, tuple[str, ...]]] = []
    for part_key, references in sorted(references_by_part_id.items()):
        peers = tuple(sorted(references, key=lambda item: (item.casefold(), item)))
        peer_symbols = {symbols[reference.casefold()].casefold() for reference in peers}
        if len(peers) < 2 or len(peer_symbols) < 2:
            continue
        display_id = min(part_ids[part_key], key=lambda item: (item.casefold(), item))
        candidate_groups.append((part_key, display_id, peers))

    pin_functions = netlist_pin_function_index(observed)
    pin_types = {
        pin.casefold(): electrical_type
        for pin, electrical_type in observed.pin_electrical_types.items()
    }
    pin_net_index = netlist_pin_net_index(observed)

    observed_pin_numbers = netlist_observed_pin_numbers_by_reference(observed)

    candidate_sources = tuple(
        _capture_part_id_candidate_source(
            part_id=display_id,
            references=peers,
            components=components,
            symbols=symbols,
            observed=observed,
            pin_functions=pin_functions,
            pin_types=pin_types,
            pin_net_index=pin_net_index,
            observed_pin_numbers=observed_pin_numbers,
            peer_assignment_groups=peer_assignment_groups,
        )
        for _, display_id, peers in candidate_groups
    )

    incomplete_identity_count = 0
    incomplete_inventory_count = 0
    incomplete_metadata_count = 0
    differing_metadata_count = 0
    eligible_peer_group_count = 0
    incomplete_inventory_references: set[str] = set()
    pin_groups: list[ConnectorPartIdPeerPinGroup] = []
    for part_key, display_id, peers in candidate_groups:
        peer_components = tuple(components[reference.casefold()] for reference in peers)
        values = {component.value.strip().casefold() for component in peer_components}
        footprints = {component.footprint.strip().casefold() for component in peer_components}
        if len(values) != 1 or "" in values or len(footprints) != 1 or "" in footprints:
            incomplete_identity_count += 1
            continue

        raw_inventories = {
            reference.casefold(): tuple(
                number
                for candidate, numbers in observed.component_pin_numbers.items()
                if candidate.casefold() == reference.casefold()
                for number in numbers
            )
            for reference in peers
        }
        folded_inventories = {
            reference: tuple(number.casefold() for number in numbers)
            for reference, numbers in raw_inventories.items()
        }
        inventory_sets = {frozenset(numbers) for numbers in folded_inventories.values()}
        invalid_inventory = (
            any(not numbers for numbers in folded_inventories.values())
            or any(len(set(numbers)) != len(numbers) for numbers in folded_inventories.values())
            or len(inventory_sets) != 1
            or any(
                not set(observed_pin_numbers.get(reference.casefold(), frozenset())).issubset(
                    set(folded_inventories[reference.casefold()])
                )
                for reference in peers
            )
        )
        if invalid_inventory:
            incomplete_inventory_count += 1
            incomplete_inventory_references.update(peers)
            continue

        pin_numbers = tuple(
            sorted(next(iter(inventory_sets)), key=lambda item: (item.casefold(), item))
        )
        displayed_numbers = {
            reference.casefold(): {
                number.casefold(): number for number in raw_inventories[reference.casefold()]
            }
            for reference in peers
        }
        pin_metadata: dict[str, tuple[str, str]] = {}
        metadata_missing = False
        metadata_differs = False
        for pin_number in pin_numbers:
            functions: list[str] = []
            electrical_types: list[str] = []
            for reference in peers:
                pin = f"{reference}.{displayed_numbers[reference.casefold()][pin_number]}"
                function = pin_functions.get(pin.casefold())
                electrical_type = pin_types.get(pin.casefold())
                if (
                    function is None
                    or native_pin_metadata_is_missing(function)
                    or electrical_type is None
                    or native_pin_metadata_is_missing(electrical_type)
                ):
                    metadata_missing = True
                    continue
                functions.append(function)
                electrical_types.append(electrical_type)
            if len(functions) == len(peers) and len(electrical_types) == len(peers):
                if (
                    len({function.strip().casefold() for function in functions}) != 1
                    or len(
                        {electrical_type.strip().casefold() for electrical_type in electrical_types}
                    )
                    != 1
                ):
                    metadata_differs = True
                else:
                    pin_metadata[pin_number] = (functions[0], electrical_types[0])
        if metadata_missing:
            incomplete_metadata_count += 1
            continue
        if metadata_differs:
            differing_metadata_count += 1
            continue

        eligible_peer_group_count += 1
        peer_symbols = tuple(
            sorted(
                {symbols[reference.casefold()] for reference in peers},
                key=lambda item: (item.casefold(), item),
            )
        )
        for pin_number in pin_numbers:
            assignments = {
                f"{reference}.{displayed_numbers[reference.casefold()][pin_number]}": tuple(
                    sorted(
                        pin_net_index.get(
                            f"{reference}.{displayed_numbers[reference.casefold()][pin_number]}".casefold(),
                            frozenset(),
                        ),
                        key=lambda item: (item.casefold(), item),
                    )
                )
                for reference in peers
            }
            for partition in partition_peer_assignments(
                assignments,
                peer_assignment_groups,
            ):
                peer_group = partition.peer_assignment_group
                scoped_assignments = partition.assignments_by_pin
                peer_review = partition.peer_assignment_basis
                if len(scoped_assignments) < 2:
                    continue
                pin_groups.append(
                    ConnectorPartIdPeerPinGroup(
                        part_id=display_id,
                        pin_number=pin_number,
                        pin_function=pin_metadata[pin_number][0],
                        pin_electrical_type=pin_metadata[pin_number][1],
                        assignments=dict(
                            sorted(
                                scoped_assignments.items(),
                                key=lambda item: (item[0].casefold(), item[0]),
                            )
                        ),
                        symbols=peer_symbols,
                        peer_assignment_group=peer_group,
                        peer_assignment_basis=peer_review,
                    )
                )
    return ConnectorPartIdPeerPinScan(
        candidate_group_count=len(candidate_groups),
        incomplete_component_identity_group_count=incomplete_identity_count,
        incomplete_pin_inventory_group_count=incomplete_inventory_count,
        incomplete_pin_metadata_group_count=incomplete_metadata_count,
        differing_pin_metadata_group_count=differing_metadata_count,
        eligible_peer_group_count=eligible_peer_group_count,
        incomplete_pin_inventory_references=tuple(
            sorted(incomplete_inventory_references, key=lambda item: (item.casefold(), item))
        ),
        pin_groups=tuple(
            sorted(
                pin_groups,
                key=lambda item: (
                    item.part_id.casefold(),
                    item.pin_number.casefold(),
                    tuple(sorted(pin.casefold() for pin in item.assignments)),
                ),
            )
        ),
        candidate_sources=candidate_sources,
    )
