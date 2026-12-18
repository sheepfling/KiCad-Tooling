"""Validate retained mapped connector signal split and sharing findings."""

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_connector_mapped_signal_candidate_evidence import (
    MAPPED_SIGNALS_SHARE_NET_RULE_ID,
    MAPPED_SIGNALS_SPLIT_NETS_RULE_ID,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_fingerprint import design_lint_fingerprint


def _signal_names(contacts: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    names: dict[str, str] = {}
    for contact in contacts:
        name = contact.interface_signal.strip()
        key = name.casefold()
        names[key] = min(names.get(key, name), name)
    return tuple(sorted(names.values(), key=lambda name: (name.casefold(), name)))


def validate_mapped_signal_findings(
    coverage: ConnectorCoverageReport | None,
    snapshot: DesignLintConnectivitySnapshot | None,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Reconcile retained signal findings with current interface and native pin evidence."""
    relevant = tuple(
        item
        for item in findings
        if item.rule_id in {MAPPED_SIGNALS_SHARE_NET_RULE_ID, MAPPED_SIGNALS_SPLIT_NETS_RULE_ID}
    )
    if not relevant:
        return
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        raise ValueError("Mapped signal findings require complete catalog coverage")
    by_pin = {
        contact.component_pin: contact
        for entry in coverage.entries
        if entry.status == "COVERED"
        for contact in entry.mapped_pins
    }
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for finding in relevant:
        evidence = finding.evidence
        if set(evidence) != {
            "component_reference",
            "component_pin",
            "interface_signal",
            "interface_role",
            "assigned_nets",
            "interface_catalog_sha256",
        }:
            raise ValueError("Mapped signal evidence has unexpected fields")
        refs, pins = evidence["component_reference"], evidence["component_pin"]
        if len(refs) != 1 or len(pins) < 2 or pins != tuple(sorted(set(pins))):
            raise ValueError(
                "Mapped signal evidence requires one reference and unique ordered pins"
            )
        if evidence["interface_catalog_sha256"] != (coverage.interface_catalog_sha256,):
            raise ValueError("Mapped signal evidence must match the retained catalog")
        matched: list[ConnectorMappedPinEvidence] = []
        for pin in pins:
            contact = by_pin.get(pin)
            if (
                pin.rpartition(".")[0] != refs[0]
                or contact is None
                or contact.role != "signal"
                or contact.unconnected_reason is not None
                or (contact.electrical_type or "").casefold() == "no_connect"
                or len(contact.nets) != 1
                or not pin_function_is_generic(contact.symbol_function)
                or not contact.interface_signal.strip()
            ):
                raise ValueError("Mapped signal evidence must match retained signal contacts")
            if snapshot is not None:
                state = snapshot.pin_states.get(pin)
                if state is None or state.net != contact.nets[0]:
                    raise ValueError("Mapped signal evidence must match native connectivity")
            matched.append(contact)
        names = _signal_names(tuple(matched))
        nets = tuple(sorted({net for contact in matched for net in contact.nets}))
        if (
            evidence["interface_role"] != ("signal",)
            or evidence["interface_signal"] != names
            or evidence["assigned_nets"] != nets
        ):
            raise ValueError("Mapped signal evidence must match retained signals and nets")
        if finding.rule_id == MAPPED_SIGNALS_SHARE_NET_RULE_ID:
            valid = len(names) >= 2 and len(nets) == 1
        else:
            valid = len(names) == 1 and len(nets) >= 2
        if not valid:
            raise ValueError("Mapped signal evidence does not support the reported relationship")
        if finding.fingerprint != design_lint_fingerprint(
            finding.rule_id, finding.subject, finding.evidence
        ):
            raise ValueError("Mapped signal fingerprint must match retained evidence")
        identity = (finding.rule_id, refs[0], pins)
        if identity in seen:
            raise ValueError("Mapped signal findings must be unique")
        seen.add(identity)
