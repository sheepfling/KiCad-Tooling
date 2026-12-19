"""Capture and compare normalized connectivity from native KiCad netlists."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .design_lint_component_identity import capture_component_identities
from .design_lint_connectivity_snapshot_models import (
    DesignLintConnectivityChange,
    DesignLintConnectivitySnapshot,
    DesignLintPinMetadataChange,
    NativePinMetadata,
    NetlistPinConnectivityState,
)
from .model_primitives import Digest, Identifier, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings


def capture_connectivity_snapshot(
    project_id: Identifier,
    observed: NetlistContract,
    source_hashes: Mapping[RepositoryPath, Digest],
    netlist_sha256: Digest,
    kicad_version: str,
    toolchain_image: str,
) -> DesignLintConnectivitySnapshot:
    """Capture per-pin net names and peer membership from one native netlist."""
    net_members: dict[str, set[str]] = {}
    pin_nets: dict[str, str] = {}
    conflicts: set[str] = set()

    for net_name, members in observed.nets.items():
        unique_members = set(members)
        if len(unique_members) != len(members):
            conflicts.add("duplicate native net member")
        net_members[net_name] = unique_members
        for pin in unique_members:
            previous = pin_nets.setdefault(pin, net_name)
            if previous != net_name:
                conflicts.add(pin)

    unconnected_pins: set[str] = set()
    for members in observed.unconnected_nets.values():
        unconnected_pins.update(members)

    conflicts.update(pin for pin in unconnected_pins if pin in pin_nets)
    conflicts.update(ambiguous_native_pin_spellings(observed))
    assigned_keys = {pin.casefold() for pin in pin_nets}
    conflicts.update(
        pin
        for pin, kind in observed.pin_electrical_types.items()
        if kind.strip().casefold() == "no_connect" and pin.casefold() in assigned_keys
    )
    component_refs = set(observed.components)
    inventory_refs = set(observed.component_pin_numbers)
    known_pins = {
        f"{reference}.{number}"
        for reference, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    observed_pins = set(pin_nets) | unconnected_pins
    complete_refs = set(observed.complete_symbol_inventories)
    missing_inventories = component_refs - inventory_refs
    unconfirmed_inventories = component_refs - complete_refs
    unknown_complete_refs = complete_refs - component_refs
    unexpected_inventories = inventory_refs - component_refs
    pins_outside_inventory = observed_pins - known_pins
    coverage_issues: list[str] = []
    if len({ref.casefold() for ref in component_refs}) != len(component_refs) or len(
        {ref.casefold() for ref in inventory_refs}
    ) != len(inventory_refs):
        conflicts.add("ambiguous component reference")
    if any(
        len({number.casefold() for number in numbers}) != len(numbers)
        for numbers in observed.component_pin_numbers.values()
    ):
        conflicts.add("ambiguous pin number")
    if missing_inventories:
        coverage_issues.append("native pin inventory is missing for one or more components")
    if unconfirmed_inventories or unknown_complete_refs:
        coverage_issues.append(
            "native symbol inventory completeness is not established for all components"
        )
    if unexpected_inventories:
        coverage_issues.append("native pin inventory contains an unknown component")
    if pins_outside_inventory:
        coverage_issues.append("native connectivity includes pins outside the declared inventories")
    if known_pins - observed_pins:
        coverage_issues.append("native assignments are missing for inventoried pins")
    if not known_pins:
        coverage_issues.append("native pin inventories contain no pins")
    if conflicts:
        coverage_issues.append("native netlist assigns one or more pins ambiguously")

    if conflicts:
        pin_states: dict[str, NetlistPinConnectivityState] = {}
    else:
        # Inventory membership alone does not establish an open connection.
        pin_states = {}
        for pin in sorted(observed_pins):
            net_name = pin_nets.get(pin)
            peers = tuple(sorted(net_members[net_name] - {pin})) if net_name is not None else ()
            pin_states[pin] = NetlistPinConnectivityState(
                net=net_name, peers=peers, explicitly_open=pin in unconnected_pins
            )

    return DesignLintConnectivitySnapshot(
        project_id=project_id,
        source_hashes=dict(sorted(source_hashes.items())),
        netlist_sha256=netlist_sha256,
        kicad_version=kicad_version,
        toolchain_image=toolchain_image,
        coverage="PARTIAL" if coverage_issues else "COMPLETE",
        pin_states=pin_states,
        component_identities=capture_component_identities(observed),
        pin_metadata={
            pin: NativePinMetadata(
                function=observed.pin_functions.get(pin),
                electrical_type=observed.pin_electrical_types.get(pin),
            )
            for pin in sorted(pin_states)
        },
        pin_metadata_coverage=(
            "COMPLETE"
            if not coverage_issues
            and set(pin_states) <= set(observed.pin_electrical_types)
            and set(observed.pin_electrical_types) <= set(pin_states)
            and set(observed.pin_functions) <= set(pin_states)
            else "PARTIAL"
        ),
        issue="; ".join(coverage_issues) if coverage_issues else None,
    )


def compare_connectivity_snapshots(
    baseline: DesignLintConnectivitySnapshot,
    current: DesignLintConnectivitySnapshot,
) -> tuple[DesignLintConnectivityChange, ...]:
    """Return stable pin-level differences; a shared net rename remains visible."""
    changes: list[DesignLintConnectivityChange] = []
    # Captured states with no net are explicitly reported open by KiCad.
    # Missing inventory pins have no state and cannot establish a change.
    before_states = casefolded_unique_index(baseline.pin_states)
    after_states = casefolded_unique_index(current.pin_states)
    if len(before_states) != len(baseline.pin_states) or len(after_states) != len(
        current.pin_states
    ):
        return ()
    display = {pin.casefold(): pin for pin in (*baseline.pin_states, *current.pin_states)}
    shared = before_states.keys() & after_states.keys()
    known = {
        pin
        for pin in shared
        if (before_states[pin].net is not None or before_states[pin].explicitly_open)
        and (after_states[pin].net is not None or after_states[pin].explicitly_open)
    }
    for pin in sorted(before_states.keys() | after_states.keys()):
        before = before_states.get(pin)
        after = after_states.get(pin)
        if before is None:
            if baseline.coverage != "COMPLETE":
                continue
            kind = "PIN_ADDED"
        elif after is None:
            if current.coverage != "COMPLETE":
                continue
            kind = "PIN_REMOVED"
        elif before != after:
            before_peers = {peer.casefold() for peer in before.peers}
            after_peers = {peer.casefold() for peer in after.peers}
            if (
                before.net == after.net
                and before.explicitly_open == after.explicitly_open
                and before_peers == after_peers
            ):
                continue
            if before.net is None and after.net is None:
                # An evidence-quality change alone does not establish rewiring.
                continue
            if (before.net is None and not before.explicitly_open) or (
                after.net is None and not after.explicitly_open
            ):
                continue
            if (
                baseline.coverage == "PARTIAL"
                or current.coverage == "PARTIAL"
                or len(known) != len(shared)
            ):
                # A missing pin can remove a peer from a partial inventory.
                # Compare only peers observed on both sides.
                net_changed = before.net != after.net
                peers_changed = (before_peers & known) != (after_peers & known)
                if not net_changed and not peers_changed:
                    continue
            kind = "ASSIGNMENT_CHANGED"
        else:
            continue
        changes.append(
            DesignLintConnectivityChange(
                pin=display[pin],
                kind=kind,
                baseline=before,
                current=after,
            )
        )
    return tuple(changes)


def compare_pin_metadata_snapshots(
    baseline: DesignLintConnectivitySnapshot,
    current: DesignLintConnectivitySnapshot,
) -> tuple[DesignLintPinMetadataChange, ...]:
    """Compare exact native pin-role fields where both snapshots retain them."""
    changes: list[DesignLintPinMetadataChange] = []
    before_metadata = casefolded_unique_index(baseline.pin_metadata)
    after_metadata = casefolded_unique_index(current.pin_metadata)
    if len(before_metadata) != len(baseline.pin_metadata) or len(after_metadata) != len(
        current.pin_metadata
    ):
        return ()
    display = {pin.casefold(): pin for pin in current.pin_metadata}
    for pin in sorted(before_metadata.keys() & after_metadata.keys()):
        before = before_metadata[pin]
        after = after_metadata[pin]
        complete_pair = (
            baseline.pin_metadata_coverage == current.pin_metadata_coverage == "COMPLETE"
        )
        changed_fields: tuple[Literal["function", "electrical_type"], ...] = tuple(
            name
            for name in ("function", "electrical_type")
            if getattr(before, name) != getattr(after, name)
            and (
                complete_pair
                or (getattr(before, name) is not None and getattr(after, name) is not None)
            )
        )
        if changed_fields:
            changes.append(
                DesignLintPinMetadataChange(
                    pin=display[pin],
                    fields_changed=changed_fields,
                    baseline=before,
                    current=after,
                )
            )
    return tuple(changes)
