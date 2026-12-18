"""Count fitted external component peers on authored pin relationship nets."""

from collections.abc import Mapping

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index


def insufficient_pin_peers(
    observed: NetlistContract, assignments: Mapping[str, str], minimum: int | None
) -> tuple[str, ...]:
    """Report pins lacking distinct fitted peer components on their assigned net.

    Components named by the rule are excluded as a group. Multiple pins on one
    external component count once. Explicitly open or ambiguous pins do not count.
    """
    if minimum is None:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in assignments}
    fitted = {ref.casefold() for ref in observed.components} - {
        ref.casefold() for ref in observed.dnp_components
    }
    peers: dict[str, set[str]] = {}
    for pin, nets in connected_pin_net_index(observed).items():
        reference = pin.rpartition(".")[0]
        if len(nets) == 1 and reference in fitted and reference not in own:
            peers.setdefault(next(iter(nets)), set()).add(reference)
    return tuple(
        f"{pin} on {net} has {len(peers.get(net, set()))} external fitted components; "
        f"requires {minimum}"
        for pin, net in sorted(assignments.items())
        if len(peers.get(net, set())) < minimum
    )
