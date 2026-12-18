"""Count fitted external component peers on authored pin relationship nets."""

from collections.abc import Mapping

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    connected_pin_net_index,
    netlist_pin_inventory_contains,
)


def insufficient_pin_peers(
    observed: NetlistContract,
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    minimum: int | None,
    peer_references: tuple[str, ...] = (),
    peer_pins: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Report pins lacking distinct fitted peer components on their assigned net.

    Components named by the rule are excluded as a group. Multiple pins on one
    external component count once. Explicitly open or ambiguous pins do not count.
    """
    if minimum is None:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    identities: dict[str, int] = {}
    for ref in observed.components:
        key = ref.casefold()
        identities[key] = identities.get(key, 0) + 1
    fitted = {ref for ref, count in identities.items() if count == 1} - {
        ref.casefold() for ref in observed.dnp_components
    }
    if peer_references:
        fitted &= {ref.casefold() for ref in peer_references}
    permitted_pins = {pin.casefold() for pin in peer_pins}
    ambiguous = ambiguous_native_pin_spellings(observed)
    peers: dict[str, set[str]] = {}
    for pin, nets in connected_pin_net_index(observed).items():
        reference = pin.rpartition(".")[0]
        if (
            len(nets) == 1
            and pin not in ambiguous
            and (not permitted_pins or pin in permitted_pins)
            and reference in fitted
            and reference not in own
            and netlist_pin_inventory_contains(observed, pin) is not False
        ):
            peers.setdefault(next(iter(nets)), set()).add(reference)
    return tuple(
        f"{pin} on {net} has {len(peers.get(net, set()))} external fitted components; "
        f"requires {minimum}"
        for pin, net in sorted(assignments.items())
        if len(peers.get(net, set())) < minimum
    )
