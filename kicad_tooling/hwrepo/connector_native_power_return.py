"""Find native named connector supply and return contacts sharing a net."""

from collections import defaultdict
from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import (
    connector_candidate_references,
    connector_power_function_key,
    is_return_function,
)
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class NativePowerReturnSharing:
    net: str
    supplies: tuple[tuple[str, str], ...]
    returns: tuple[tuple[str, str], ...]


def native_power_return_sharing(
    observed: NetlistContract, declared_references: tuple[str, ...] = ()
) -> tuple[NativePowerReturnSharing, ...]:
    """Review named supply and return roles on one exact native net."""
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_references)
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    symbols = casefolded_unique_index(observed.component_symbols)
    types = casefolded_unique_index(observed.pin_electrical_types)
    functions = casefolded_unique_index(observed.pin_functions)
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    groups: dict[str, dict[str, list[tuple[str, str]]]] = defaultdict(
        lambda: {"supply": [], "return": []}
    )
    for pin, function in sorted(observed.pin_functions.items()):
        ref, separator, _ = pin.rpartition(".")
        key = ref.casefold()
        net = assignments.get(pin.casefold())
        if (
            not separator
            or key not in connectors
            or key in dnp
            or key not in complete
            or not symbols.get(key)
            or functions.get(pin.casefold()) != function
            or types.get(pin.casefold(), "").casefold() not in {"passive", "power_in", "power_out"}
            or net is None
        ):
            continue
        if is_return_function(function):
            groups[net]["return"].append((pin, function))
        elif connector_power_function_key(function) is not None:
            groups[net]["supply"].append((pin, function))
    return tuple(
        NativePowerReturnSharing(net, tuple(roles["supply"]), tuple(roles["return"]))
        for net, roles in sorted(groups.items())
        if roles["supply"] and roles["return"]
    )
