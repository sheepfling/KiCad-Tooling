"""Compare explicit project connector voltage domains with native net labels."""

from dataclasses import dataclass
from decimal import Decimal

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_mapped_role_contacts import source_matched_role_contacts
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value, explicit_voltage_rail_value


@dataclass(frozen=True, slots=True)
class MappedVoltageLabelMismatch:
    contact: ConnectorMappedPinEvidence
    domain_voltage: Decimal
    net_voltage: Decimal


def mapped_voltage_label_mismatches(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedVoltageLabelMismatch, ...]:
    """Compare only explicit numeric domain names in complete current supply maps."""
    if coverage is None:
        return ()
    findings: list[MappedVoltageLabelMismatch] = []
    for contact in source_matched_role_contacts(observed, coverage, "supply"):
        domain = explicit_voltage_rail_value(str(contact.voltage_domain))
        net = explicit_ground_or_voltage_value(contact.nets[0])
        if domain is not None and net is not None and domain != net:
            findings.append(MappedVoltageLabelMismatch(contact, domain, net))
    return tuple(findings)
