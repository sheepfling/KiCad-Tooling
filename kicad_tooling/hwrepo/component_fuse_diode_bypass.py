"""Review supported diodes directly spanning a fitted fuse."""

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .component_diode_symbols import diode_terminal_numbers
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class FuseDiodeBypass:
    fuse: str
    fuse_symbol: str
    fuse_pins: tuple[str, str]
    fuse_nets: tuple[str, str]
    diode: str
    diode_symbol: str
    anode: str
    cathode: str
    anode_net: str
    cathode_net: str


def fuse_diode_bypasses(observed: NetlistContract) -> tuple[FuseDiodeBypass, ...]:
    """Find direct diode branches without assuming operating polarity."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    fitted = {ref.casefold() for ref in observed.components}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    diodes: dict[frozenset[str], list[tuple[str, str, str, str, str, str]]] = {}
    for ref, symbol in sorted(observed.component_symbols.items()):
        key = ref.casefold()
        if key not in fitted or key in dnp or key not in complete or symbols.get(key) != symbol:
            continue
        roles = diode_terminal_numbers(
            ref, symbol, inventories.get(key, ()), observed.pin_functions
        )
        if roles is None:
            continue
        anode, cathode = f"{ref}.{roles.anode}", f"{ref}.{roles.cathode}"
        a, k = assignments.get(anode.casefold()), assignments.get(cathode.casefold())
        if a is None or k is None or a == k:
            continue
        diodes.setdefault(frozenset((a, k)), []).append((ref, symbol, anode, cathode, a, k))

    findings: list[FuseDiodeBypass] = []
    for fuse in passive_terminal_inventory(observed):
        first, second = fuse.nets
        if (
            fuse.symbol not in {"Device:Fuse", "Device:Polyfuse"}
            or first is None
            or second is None
            or first == second
        ):
            continue
        for ref, symbol, anode, cathode, a, k in diodes.get(frozenset((first, second)), ()):
            findings.append(
                FuseDiodeBypass(
                    fuse.reference,
                    fuse.symbol,
                    fuse.pins,
                    (first, second),
                    ref,
                    symbol,
                    anode,
                    cathode,
                    a,
                    k,
                )
            )
    return tuple(findings)
