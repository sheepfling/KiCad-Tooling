"""Compare an explicitly zero-volt mapped return with a negative rail label."""

from dataclasses import dataclass
from decimal import Decimal

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_mapped_role_contacts import source_matched_role_contacts
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value, explicit_voltage_rail_value


@dataclass(frozen=True, slots=True)
class MappedReturnVoltageMismatch:
    contact: ConnectorMappedPinEvidence
    net_voltage: Decimal


def mapped_return_voltage_mismatches(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedReturnVoltageMismatch, ...]:
    """Review zero-reference returns on negative labels using current mapped evidence."""
    if coverage is None:
        return ()
    findings: list[MappedReturnVoltageMismatch] = []
    for contact in source_matched_role_contacts(observed, coverage, "return"):
        if explicit_ground_or_voltage_value(str(contact.voltage_domain)) != 0:
            continue
        net = explicit_voltage_rail_value(contact.nets[0])
        if net is not None and net < 0:
            findings.append(MappedReturnVoltageMismatch(contact, net))
    return tuple(findings)
