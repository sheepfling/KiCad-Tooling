"""Find additional divider tap peers whose loading is outside the mapped model."""

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .signal_divider_models import SignalDividerRequirement


def unmodeled_divider_peers(
    requirement: SignalDividerRequirement,
    observed: NetlistContract,
    pins_by_net: Mapping[str, AbstractSet[str]],
) -> tuple[str, ...]:
    """Identify fitted tap peers with active or unknown electrical types.

    Passive resistor and capacitor branches have separate checks. Passive
    connectors and test points do not establish a load by themselves.
    """
    mapped = {
        pin.casefold()
        for pin in (
            requirement.receiver_pin,
            requirement.upper_resistor.divider_pin,
            requirement.lower_resistor.divider_pin,
        )
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    types = casefolded_unique_index(observed.pin_electrical_types)
    symbols = casefolded_unique_index(observed.component_symbols)
    peers: list[str] = []
    for pin, nets in pins_by_net.items():
        if (
            pin in mapped
            or pin.rpartition(".")[0] in dnp
            or not any(net.casefold() == requirement.input_net.casefold() for net in nets)
        ):
            continue
        kind = types.get(pin)
        symbol = symbols.get(pin.rpartition(".")[0])
        if kind is None and symbol is not None and is_capacitor_symbol(symbol):
            # Capacitor branches are handled by the acquisition-model check.
            continue
        if kind is None or kind.casefold() != "passive":
            peers.append(pin)
    return tuple(sorted(peers))
