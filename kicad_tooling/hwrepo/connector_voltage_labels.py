"""Recognize explicit voltage tokens on inventoried connector contacts."""

import re
from decimal import Decimal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_voltage_rail_value

# Only these exact interface prefixes may qualify a numeric voltage token.
_INTERFACE_PREFIX = re.compile(r"^(?:USB|SERIAL|UART|RS232|RS485|CAN|SPI|I2C)_(.+)$", re.IGNORECASE)


def connector_voltage_label_values(
    observed: NetlistContract,
) -> dict[str, Decimal]:
    """Return numeric compound labels only for fully inventoried native connectors."""
    functions = casefolded_unique_index(observed.pin_functions)
    qualified = {
        pin: match.group(1)
        for pin, function in functions.items()
        if (match := _INTERFACE_PREFIX.fullmatch(function.strip())) is not None
    }
    if not qualified:
        return {}
    connectors = {reference.casefold() for reference in connector_candidate_references(observed)}
    complete = {reference.casefold() for reference in observed.complete_symbol_inventories}
    symbols = casefolded_unique_index(observed.component_symbols)
    types = casefolded_unique_index(observed.pin_electrical_types)
    values: dict[str, Decimal] = {}
    for pin, token in qualified.items():
        reference, separator, _ = pin.rpartition(".")
        if (
            not separator
            or reference not in connectors & complete
            or not symbols.get(reference)
            or types.get(pin, "").casefold() not in {"passive", "power_in", "power_out"}
        ):
            continue
        value = explicit_voltage_rail_value(token)
        if value is not None:
            values[pin] = value
    return values
