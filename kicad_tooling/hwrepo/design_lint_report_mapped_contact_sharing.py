"""Validate retained mapped connector role-sharing findings."""

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding

_ROLE_PAIRS = {
    "connector.mapped_shield_signal_share_net": ("shield", "signal"),
    "connector.mapped_signal_return_share_net": ("return", "signal"),
    "connector.mapped_signal_supply_share_net": ("supply", "signal"),
    "connector.mapped_supply_return_share_net": ("supply", "return"),
    "connector.mapped_shield_supply_share_net": ("supply", "shield"),
    "connector.mapped_shield_return_share_net": ("shield", "return"),
}


def validate_mapped_contact_sharing_findings(
    coverage: ConnectorCoverageReport | None,
    snapshot: DesignLintConnectivitySnapshot | None,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Reject altered roles, catalog identities and native assignments in saved findings."""
    relevant = tuple(item for item in findings if item.rule_id in _ROLE_PAIRS)
    if not relevant:
        return
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        raise ValueError("Mapped contact sharing requires complete catalog coverage")
    contacts = {
        contact.component_pin: contact
        for entry in coverage.entries
        if entry.status == "COVERED"
        for contact in entry.mapped_pins
    }
    seen: set[tuple[str, str]] = set()
    for finding in relevant:
        first, second = _ROLE_PAIRS[finding.rule_id]
        evidence = finding.evidence
        keys = {
            f"{first}_component_pin",
            f"{first}_interface_signal",
            f"{second}_component_pin",
            f"{second}_interface_signal",
            "assigned_net",
            "interface_catalog_sha256",
        }
        nets = evidence.get("assigned_net", ())
        if set(evidence) != keys or len(nets) != 1:
            raise ValueError("Mapped contact sharing evidence has unexpected fields")
        net = nets[0]
        identity = (finding.rule_id, net)
        if identity in seen:
            raise ValueError("Mapped contact sharing findings must have unique rule and net")
        seen.add(identity)
        if evidence["interface_catalog_sha256"] != (coverage.interface_catalog_sha256,):
            raise ValueError("Mapped contact sharing must match the retained catalog")
        for role in (first, second):
            pins = evidence[f"{role}_component_pin"]
            if not pins or pins != tuple(sorted(set(pins))):
                raise ValueError("Mapped contact sharing requires ordered unique contacts")
            matched: list[str] = []
            for pin in pins:
                contact = contacts.get(pin)
                if (
                    contact is None
                    or contact.role != role
                    or contact.nets != (net,)
                    or contact.unconnected_reason is not None
                ):
                    raise ValueError(
                        "Mapped contact sharing must match retained contact roles and nets"
                    )
                if snapshot is not None:
                    state = snapshot.pin_states.get(pin)
                    if state is None or state.net != net:
                        raise ValueError("Mapped contact sharing must match native connectivity")
                matched.append(contact.interface_signal)
            names = tuple(
                sorted(set(matched), key=str.casefold if "signal" in (first, second) else None)
            )
            if evidence[f"{role}_interface_signal"] != names:
                raise ValueError("Mapped contact sharing must match retained interface signals")
