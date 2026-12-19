"""Bound compound native connector supply roles to complete pin inventories."""

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references, connector_power_function_key
from .netlist_contract_models import NetlistContract


def native_connector_supply_key(
    observed: NetlistContract, pin: str, function: str, declared_references: tuple[str, ...] = ()
) -> str | None:
    """Recognize a supply role on a fully inventoried native connector contact."""
    supply = connector_power_function_key(function)
    if supply is None:
        return None
    reference, separator, _ = pin.rpartition(".")
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_references)
    }
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    types = casefolded_unique_index(observed.pin_electrical_types)
    if (
        not separator
        or reference.casefold() not in connectors & complete
        or types.get(pin.casefold(), "").casefold() not in {"passive", "power_in", "power_out"}
    ):
        return None
    return supply
