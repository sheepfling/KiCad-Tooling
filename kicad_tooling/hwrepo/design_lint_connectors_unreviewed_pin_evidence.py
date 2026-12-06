"""Current source-bound evidence for connector pins omitted from authored review."""

from __future__ import annotations

from collections.abc import Mapping

from .connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorUnreviewedPinEvidence,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

_REVIEWABLE_ENTRY_STATUSES = frozenset({"UNDECLARED", "INCOMPLETE"})


def current_unreviewed_assigned_connector_pins(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[tuple[ConnectorCoverageEntry, ConnectorUnreviewedPinEvidence], ...]:
    """Return assigned, unaccounted pins whose coverage matches the current netlist."""
    return _current_unreviewed_connector_pins(observed, coverage, assigned=True)


def current_unreviewed_open_connector_pins(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[tuple[ConnectorCoverageEntry, ConnectorUnreviewedPinEvidence], ...]:
    """Return open, unaccounted pins whose coverage matches the current netlist."""
    return _current_unreviewed_connector_pins(observed, coverage, assigned=False)


def _current_unreviewed_connector_pins(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    *,
    assigned: bool,
) -> tuple[tuple[ConnectorCoverageEntry, ConnectorUnreviewedPinEvidence], ...]:
    """Match unaccounted pin evidence to the current native symbol and net inventory."""
    if coverage is None or coverage.inventory_review_basis is None:
        return ()

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    observed_nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            observed_nets_by_pin.setdefault(pin.casefold(), set()).add(net)

    current: list[tuple[ConnectorCoverageEntry, ConnectorUnreviewedPinEvidence]] = []
    for entry in sorted(
        coverage.entries, key=lambda item: (item.reference.casefold(), item.reference)
    ):
        if (
            entry.status not in _REVIEWABLE_ENTRY_STATUSES
            or entry.reference.casefold() in dnp_references
        ):
            continue
        unaccounted = {number.casefold() for number in entry.component_pins_unaccounted}
        for pin in entry.unreviewed_component_pin_evidence:
            reference, separator, pin_number = pin.component_pin.rpartition(".")
            native_pin = pin.component_pin.casefold()
            if (
                not separator
                or reference.casefold() != entry.reference.casefold()
                or pin_number.casefold() not in unaccounted
                or pin.electrical_type is None
                or bool(pin.nets) != assigned
                or observed.pin_functions.get(pin.component_pin) != pin.symbol_function
                or observed.pin_electrical_types.get(pin.component_pin, "").strip().casefold()
                != pin.electrical_type.strip().casefold()
                or tuple(sorted(observed_nets_by_pin.get(native_pin, ()))) != pin.nets
            ):
                continue
            current.append((entry, pin))
    return tuple(current)


def unreviewed_connector_pin_candidate_evidence(
    coverage: ConnectorCoverageReport,
    entry: ConnectorCoverageEntry,
    pin: ConnectorUnreviewedPinEvidence,
    native_netlist_sha256: Digest,
) -> Mapping[str, tuple[str, ...]]:
    """Bind one unreviewed connector pin candidate to its coverage and netlist sources."""
    return {
        "connector_reference": (entry.reference,),
        "component_pin": (pin.component_pin,),
        "native_electrical_type": (pin.electrical_type or "<unknown>",),
        "native_symbol_function": (pin.symbol_function or "<unnamed>",),
        "assigned_nets": pin.nets,
        "connector_review_status": (entry.status,),
        "connector_inventory_review_basis": (coverage.inventory_review_basis or "<missing>",),
        "interface_catalog_path": (coverage.interface_catalog_path or "not-available",),
        "interface_catalog_sha256": (coverage.interface_catalog_sha256 or "not-available",),
        "native_netlist_sha256": (native_netlist_sha256,),
    }
