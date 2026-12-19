"""Compare mapped zero-reference returns with explicit native voltage functions."""

from dataclasses import dataclass
from decimal import Decimal

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_voltage_labels import connector_voltage_label_values
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value, explicit_voltage_rail_value


@dataclass(frozen=True, slots=True)
class MappedReturnFunctionVoltageMismatch:
    contact: ConnectorMappedPinEvidence
    function_voltage: Decimal


def mapped_return_function_voltage_mismatches(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedReturnFunctionVoltageMismatch, ...]:
    """Review explicit nonzero pin voltage labels on mapped zero-reference returns."""
    if coverage is None:
        return ()
    connector_values = connector_voltage_label_values(observed)
    results: list[MappedReturnFunctionVoltageMismatch] = []
    for contact in source_matched_role_contacts(observed, coverage, "return"):
        if explicit_ground_or_voltage_value(str(contact.voltage_domain)) != 0:
            continue
        voltage = explicit_voltage_rail_value(contact.symbol_function or "")
        if voltage is None:
            voltage = connector_values.get(contact.component_pin.casefold())
        if voltage is not None and voltage != 0:
            results.append(MappedReturnFunctionVoltageMismatch(contact, voltage))
    return tuple(results)
