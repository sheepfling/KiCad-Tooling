"""Exact source-bound scope for footprint-only connector review candidates."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageEntry, ConnectorCoverageReport
from .connector_footprint_inventory_candidates import electrical_connector_footprint_library
from .connector_identity import connector_candidate_references
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def footprint_only_connector_inventory_entries(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    *,
    netlist_sha256: Digest | None,
) -> tuple[ConnectorCoverageEntry, ...]:
    """Return exact, undeclared footprint candidates bound to the current netlist."""
    if coverage is None or netlist_sha256 is None or coverage.netlist_sha256 != netlist_sha256:
        return ()

    known_connectors = {
        reference.casefold() for reference in connector_candidate_references(observed)
    }
    components = {
        reference.casefold(): (reference, component)
        for reference, component in observed.components.items()
    }
    symbols = {reference.casefold(): reference for reference in observed.component_symbols}
    entries: list[ConnectorCoverageEntry] = []
    for entry in coverage.entries:
        key = entry.reference.casefold()
        footprint = entry.footprint_candidate_evidence
        component = components.get(key)
        if (
            entry.status != "UNDECLARED"
            or footprint is None
            or not electrical_connector_footprint_library(footprint.library)
            or key in known_connectors
            or component is None
            or component[0] != entry.reference
            or component[1].footprint != f"{footprint.library}:{footprint.footprint}"
            or symbols.get(key) != entry.reference
        ):
            continue
        entries.append(entry)

    return tuple(sorted(entries, key=lambda item: (item.reference.casefold(), item.reference)))
