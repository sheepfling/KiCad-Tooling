"""Select current fitted connector contacts with one mapped role and native net."""

from __future__ import annotations

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_peer_pin_models import ConnectorPinRole
from .netlist_contract_models import NetlistContract


def source_matched_role_contacts(
    observed: NetlistContract, coverage: ConnectorCoverageReport, role: ConnectorPinRole
) -> tuple[ConnectorMappedPinEvidence, ...]:
    """Select assigned contacts only from complete, current interface evidence."""
    if coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {reference.casefold() for reference in observed.dnp_components}
    return tuple(
        item
        for pin, item in sorted(source_matched_connector_pin_evidence(observed, coverage).items())
        if pin.rpartition(".")[0].casefold() not in dnp
        and item.role == role
        and item.voltage_domain
        and item.unconnected_reason is None
        and len(item.nets) == 1
    )
