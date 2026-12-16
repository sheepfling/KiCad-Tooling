"""Validate saved connector endpoint findings against retained source evidence."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding

RULE_ID = "connector.board_side_endpoint_missing"


def validate_connector_board_side_findings(
    coverage: ConnectorCoverageReport | None,
    snapshot: DesignLintConnectivitySnapshot | None,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Reject findings that disagree with the retained interface map or native net."""
    relevant = tuple(finding for finding in findings if finding.rule_id == RULE_ID)
    if not relevant:
        return
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        raise ValueError("Connector endpoint findings require complete interface coverage")
    contacts = {
        contact.component_pin: contact
        for entry in coverage.entries
        if entry.status == "COVERED"
        for contact in entry.mapped_pins
    }
    seen: set[str] = set()
    for finding in relevant:
        evidence = finding.evidence
        pins = evidence.get("contact", ())
        if len(pins) != 1 or pins[0] in seen:
            raise ValueError("Connector endpoint findings require unique contacts")
        pin = pins[0]
        seen.add(pin)
        contact = contacts.get(pin)
        if (
            contact is None
            or contact.role not in {"supply", "return"}
            or not contact.voltage_domain
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
        ):
            raise ValueError("Connector endpoint finding must match a mapped supply or return")
        expected = {
            "contact": (pin,),
            "role": (contact.role,),
            "net": contact.nets,
            "interface_pin": (contact.interface_pin_number,),
            "interface_catalog_sha256": (coverage.interface_catalog_sha256,),
        }
        if dict(evidence) != expected:
            raise ValueError("Connector endpoint finding must match retained interface evidence")
        if snapshot is not None:
            state = snapshot.pin_states.get(pin)
            if state is None or state.net != contact.nets[0]:
                raise ValueError(
                    "Connector endpoint finding must match the native connectivity snapshot"
                )
