"""Validate saved connector endpoint findings against retained source evidence."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding
from .design_lint_fingerprint import design_lint_fingerprint

RULE_ID = "connector.board_side_endpoint_missing"


def validate_connector_board_side_findings(
    coverage: ConnectorCoverageReport | None,
    snapshot: DesignLintConnectivitySnapshot | None,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Reject findings that disagree with the retained interface map or native net."""
    for rule_id, roles in (
        (RULE_ID, frozenset({"supply", "return"})),
        ("connector.signal_board_side_endpoint_missing", frozenset({"signal"})),
    ):
        _validate_board_side_findings(coverage, snapshot, findings, rule_id, roles)


def _validate_board_side_findings(
    coverage: ConnectorCoverageReport | None,
    snapshot: DesignLintConnectivitySnapshot | None,
    findings: tuple[DesignLintFinding, ...],
    rule_id: str,
    roles: frozenset[str],
) -> None:
    relevant = tuple(finding for finding in findings if finding.rule_id == rule_id)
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
            or contact.role not in roles
            or not contact.voltage_domain
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
        ):
            raise ValueError("Connector endpoint finding must match a mapped contact role")
        expected: dict[str, tuple[str, ...]] = {
            "contact": (pin,),
            "role": (contact.role,),
            "net": contact.nets,
            "interface_pin": (contact.interface_pin_number,),
            "interface_catalog_sha256": (coverage.interface_catalog_sha256,),
        }
        if rule_id == "connector.signal_board_side_endpoint_missing":
            peers = evidence.get("native_peers", ())
            if tuple(sorted(set(peers))) != peers or pin in peers:
                raise ValueError("Signal endpoint finding needs canonical native peers")
            expected["native_peers"] = peers
        if dict(evidence) != expected:
            raise ValueError("Connector endpoint finding must match retained interface evidence")
        if snapshot is not None:
            state = snapshot.pin_states.get(pin)
            if (
                state is None
                or state.net != contact.nets[0]
                or (
                    rule_id == "connector.signal_board_side_endpoint_missing"
                    and state.peers != evidence["native_peers"]
                )
            ):
                raise ValueError(
                    "Connector endpoint finding must match the native connectivity snapshot"
                )
        if finding.fingerprint != design_lint_fingerprint(
            finding.rule_id, finding.subject, finding.evidence
        ):
            raise ValueError("Connector endpoint fingerprint must match retained evidence")
