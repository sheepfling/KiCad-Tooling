"""Count fitted external component peers on authored pin relationship nets."""

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    connected_pin_net_index,
    netlist_pin_net_assignments,
)


def insufficient_pin_peers(
    observed: NetlistContract,
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    minimum: int | None,
    peer_references: tuple[str, ...] = (),
    peer_pins: tuple[str, ...] = (),
    *,
    index: dict[str, set[tuple[str, str]]] | None = None,
) -> tuple[str, ...]:
    """Report pins lacking distinct fitted peer components on their assigned net.

    Components named by the rule are excluded as a group. Multiple pins on one
    external component count once. Explicitly open or ambiguous pins do not count.
    """
    if minimum is None:
        return ()
    if index is None:
        index = fitted_peer_net_index(observed)
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    refs = {ref.casefold() for ref in peer_references}
    pins = {pin.casefold() for pin in peer_pins}
    return tuple(
        f"{pin} on {net} has {len(peers)} external fitted components; requires {minimum}"
        for pin, net in sorted(assignments.items())
        if len(
            peers := {
                ref
                for ref, peer_pin in index.get(net, ())
                if ref not in own and (not refs or ref in refs) and (not pins or peer_pin in pins)
            }
        )
        < minimum
    )


def fitted_peer_net_index(observed: NetlistContract) -> dict[str, set[tuple[str, str]]]:
    """Index unambiguous native assignments to distinct fitted component pins."""
    identities: dict[str, int] = {}
    for ref in observed.components:
        key = ref.casefold()
        identities[key] = identities.get(key, 0) + 1
    fitted = {ref for ref, count in identities.items() if count == 1} - {
        ref.casefold() for ref in observed.dnp_components
    }
    symbols = casefolded_unique_index(observed.component_symbols)
    fitted = {
        ref for ref in fitted if ref in symbols and not symbols[ref].casefold().startswith("power:")
    }
    inventory_rows: dict[str, list[tuple[str, ...]]] = {}
    for ref, numbers in observed.component_pin_numbers.items():
        inventory_rows.setdefault(ref.casefold(), []).append(numbers)
    inventories: dict[str, set[str] | None] = {}
    invalid: set[str] = set()
    for ref in fitted:
        rows = inventory_rows.get(ref, [])
        if not rows:
            inventories[ref] = None
        elif len(rows) == 1 and len({n.casefold() for n in rows[0]}) == len(rows[0]):
            inventories[ref] = {n.casefold() for n in rows[0]}
        else:
            invalid.add(ref)
    occurrences = netlist_pin_net_assignments(observed)
    ambiguous = (
        ambiguous_native_pin_spellings(observed)
        | {pin for pin, nets in occurrences.items() if len(nets) != 1}
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.strip().casefold() == "no_connect"
        }
    )
    peers: dict[str, set[tuple[str, str]]] = {}
    for pin, nets in connected_pin_net_index(observed).items():
        reference, _, number = pin.rpartition(".")
        inventory = inventories.get(reference)
        if (
            len(nets) == 1
            and pin not in ambiguous
            and reference in fitted
            and reference not in invalid
            and (inventory is None or number in inventory)
        ):
            peers.setdefault(next(iter(nets)), set()).add((reference, pin))
    return peers


def missing_required_peer_pins(
    index: dict[str, set[tuple[str, str]]],
    assignments: Mapping[str, str],
    required: tuple[str, ...],
) -> tuple[str, ...]:
    """Require each reviewed external pin on the single common assigned net."""
    if not required or len(set(assignments.values())) != 1:
        return ()
    net = next(iter(assignments.values()))
    observed = {pin for _, pin in index.get(net, ())}
    return tuple(pin for pin in sorted(required) if pin.casefold() not in observed)
