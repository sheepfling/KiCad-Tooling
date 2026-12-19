"""Opt-in review for generic connector peer contacts open without a common anchor."""

from __future__ import annotations

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_coverage_models import ConnectorMappedPinEvidenceByComponentPin
from .connector_identity import (
    connector_candidate_references,
    partition_peer_assignments,
    pin_function_is_generic,
)
from .connector_peer_pin_types import generic_connector_peer_pin_type
from .design_lint_connector_unanchored_all_open_candidate_evidence import (
    UnanchoredAllOpenPeerPinCandidate,
    UnanchoredAllOpenPeerPinEvidence,
    UnanchoredPeerOpenPin,
    unanchored_peer_assignment_context,
)
from .design_lint_types import Candidate
from .native_pin_evidence import unreliable_assigned_native_pins
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index


def unanchored_all_open_generic_connector_peer_pin_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin | None = None,
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Review generic contacts open on every exact-symbol peer without a shared anchor.

    This low-confidence rule is opt-in. It requires complete identical pin
    inventories and matching target pin metadata, then reports only groups for
    which no other pin is assigned to one common exact net on every peer.
    """
    reviewed = {
        pin.casefold(): evidence for pin, evidence in (reviewed_connector_pins or {}).items()
    }
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    symbols = {
        reference.casefold(): (reference, symbol)
        for reference, symbol in observed.component_symbols.items()
    }
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    functions = {pin.casefold(): value for pin, value in observed.pin_functions.items()}
    electrical_types = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_electrical_types.items()
    }
    nets_by_pin = connected_pin_net_index(observed)
    unreliable_pins = unreliable_assigned_native_pins(observed)
    observed_pins: dict[str, set[str]] = {}
    for pin in (*observed.pin_functions, *observed.pin_electrical_types):
        reference, number = pin.rsplit(".", 1)
        observed_pins.setdefault(reference.casefold(), set()).add(number.casefold())
    for pins in (*observed.nets.values(), *observed.unconnected_nets.values()):
        for pin in pins:
            reference, number = pin.rsplit(".", 1)
            observed_pins.setdefault(reference.casefold(), set()).add(number.casefold())

    symbols_to_peers: dict[str, list[tuple[str, str]]] = {}
    for reference_key, (reference, symbol) in symbols.items():
        if (
            reference_key in connector_references
            and reference_key not in dnp
            and reference_key in inventories
        ):
            symbols_to_peers.setdefault(symbol.casefold(), []).append((reference, symbol))

    found: list[Candidate] = []
    for peer_symbols in symbols_to_peers.values():
        peers = tuple(sorted(peer_symbols, key=lambda item: (item[0].casefold(), item[0])))
        if len(peers) < 2:
            continue
        references = tuple(reference for reference, _symbol in peers)
        raw_inventories = {
            reference.casefold(): inventories[reference.casefold()] for reference in references
        }
        folded_inventories = {
            reference: tuple(number.casefold() for number in numbers)
            for reference, numbers in raw_inventories.items()
        }
        inventory_sets = {frozenset(numbers) for numbers in folded_inventories.values()}
        if (
            len(inventory_sets) != 1
            or any(not numbers for numbers in folded_inventories.values())
            or any(len(set(numbers)) != len(numbers) for numbers in folded_inventories.values())
            or any(
                not observed_pins.get(reference.casefold(), set()).issubset(
                    set(folded_inventories[reference.casefold()])
                )
                for reference in references
            )
        ):
            continue

        pin_numbers = tuple(
            sorted(next(iter(inventory_sets)), key=lambda item: (item.casefold(), item))
        )
        displayed_numbers = {
            reference.casefold(): {
                number.casefold(): number for number in raw_inventories[reference.casefold()]
            }
            for reference in references
        }
        for pin_number in pin_numbers:
            assignments = {
                f"{reference}.{displayed_numbers[reference.casefold()][pin_number]}": tuple(
                    sorted(
                        nets_by_pin.get(
                            f"{reference}.{displayed_numbers[reference.casefold()][pin_number]}".casefold(),
                            set(),
                        ),
                        key=lambda item: (item.casefold(), item),
                    )
                )
                for reference in references
            }
            if any(assignments.values()):
                continue
            if any(
                f"{reference}.{displayed_numbers[reference.casefold()][number]}".casefold()
                in unreliable_pins
                for reference in references
                for number in pin_numbers
            ):
                continue

            pin_keys = tuple(pin.casefold() for pin in assignments)
            if not all(pin_function_is_generic(functions.get(pin)) for pin in pin_keys):
                continue
            function_signatures = {
                " ".join((functions.get(pin) or "").strip().casefold().split()) for pin in pin_keys
            }
            if len(function_signatures) != 1:
                continue
            pin_type = generic_connector_peer_pin_type(pin_keys, electrical_types)
            if pin_type is None:
                continue
            if any(
                (reviewed_pin := reviewed.get(pin)) is not None
                and (reviewed_pin.role is not None or reviewed_pin.unconnected_reason is not None)
                for pin in pin_keys
            ):
                continue

            for partition in partition_peer_assignments(assignments, peer_assignment_groups):
                scoped_assignments = partition.assignments_by_pin
                scoped_references = tuple(
                    sorted(
                        {pin.rsplit(".", 1)[0] for pin in scoped_assignments},
                        key=lambda item: (item.casefold(), item),
                    )
                )
                if len(scoped_references) < 2 or any(scoped_assignments.values()):
                    continue

                common_anchor = False
                for anchor_number in pin_numbers:
                    if anchor_number == pin_number:
                        continue
                    anchor_assignments = tuple(
                        tuple(
                            sorted(
                                nets_by_pin.get(
                                    f"{reference}.{displayed_numbers[reference.casefold()][anchor_number]}".casefold(),
                                    set(),
                                ),
                                key=lambda item: (item.casefold(), item),
                            )
                        )
                        for reference in scoped_references
                    )
                    if (
                        anchor_assignments
                        and len(set(anchor_assignments)) == 1
                        and len(anchor_assignments[0]) == 1
                    ):
                        common_anchor = True
                        break
                if common_anchor:
                    continue

                scoped_pins = tuple(
                    sorted(scoped_assignments, key=lambda item: (item.casefold(), item))
                )
                target_display_number = displayed_numbers[scoped_references[0].casefold()][
                    pin_number
                ]
                context_pin_numbers = tuple(
                    displayed_numbers[scoped_references[0].casefold()][number]
                    for number in pin_numbers
                )
                context = unanchored_peer_assignment_context(
                    observed,
                    scoped_references,
                    context_pin_numbers,
                    target_display_number,
                )
                source = UnanchoredAllOpenPeerPinEvidence(
                    observed=observed,
                    symbol=peers[0][1],
                    pin_number=target_display_number,
                    pin_electrical_type=pin_type,
                    open_pins=tuple(
                        UnanchoredPeerOpenPin(
                            pin=pin,
                            assignments=scoped_assignments[pin],
                            pin_function=functions.get(pin.casefold()),
                            pin_electrical_type=electrical_types[pin.casefold()],
                        )
                        for pin in scoped_pins
                    ),
                    comparison_context=context,
                    peer_assignment_group=partition.peer_assignment_group,
                    peer_assignment_basis=partition.peer_assignment_basis,
                )
                found.append(UnanchoredAllOpenPeerPinCandidate.from_source_evidence(source))

    return tuple(
        sorted(
            found,
            key=lambda item: (item.rule_id, item.subject, tuple(sorted(item.evidence))),
        )
    )
