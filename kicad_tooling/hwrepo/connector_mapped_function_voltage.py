"""Compare mapped supply domains with explicit native pin-function voltages."""

from dataclasses import dataclass
from decimal import Decimal

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_voltage_labels import connector_voltage_label_values
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value, explicit_voltage_rail_value


@dataclass(frozen=True, slots=True)
class MappedFunctionVoltageMismatch:
    contact: ConnectorMappedPinEvidence
    domain_voltage: Decimal
    function_voltage: Decimal


def mapped_function_voltage_mismatches(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedFunctionVoltageMismatch, ...]:
    """Compare explicit source-matched labels regardless of the assigned net name."""
    if coverage is None:
        return ()
    connector_values = connector_voltage_label_values(observed)
    results: list[MappedFunctionVoltageMismatch] = []
    for contact in source_matched_role_contacts(observed, coverage, "supply"):
        domain = explicit_voltage_rail_value(str(contact.voltage_domain))
        function = explicit_ground_or_voltage_value(contact.symbol_function or "")
        if function is None:
            function = connector_values.get(contact.component_pin.casefold())
        if domain is not None and function is not None and domain != function:
            results.append(MappedFunctionVoltageMismatch(contact, domain, function))
    return tuple(results)
