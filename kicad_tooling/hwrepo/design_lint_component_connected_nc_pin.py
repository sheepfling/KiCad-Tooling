"""Review fitted schematic pins named NC when the native netlist assigns them."""

from __future__ import annotations

from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID = "component.nc_named_pin_assigned"


def nc_named_pin_assignment_candidates(
    observed: NetlistContract,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Return review prompts for exact NC-function pins assigned to one net.

    Native function names and net assignments are only a review signal. The
    meaning of NC remains component-specific, and no-connect markers and PCB
    copper are outside the normalized netlist contract.
    """
    if native_netlist_sha256 is None:
        return ()

    components = {reference.casefold(): reference for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    symbols = {
        reference.casefold(): (reference, symbol)
        for reference, symbol in observed.component_symbols.items()
    }
    inventory = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets_by_pin.setdefault(pin.casefold(), set()).add(net)

    candidates: list[Candidate] = []
    for pin, function in observed.pin_functions.items():
        if function.strip().casefold() != "nc" or "." not in pin:
            continue
        reference, number = pin.rsplit(".", 1)
        reference_key = reference.casefold()
        pin_key = pin.casefold()
        assigned_nets = nets_by_pin.get(pin_key, set())
        symbol_record = symbols.get(reference_key)
        if (
            reference_key not in components
            or reference_key in dnp
            or symbol_record is None
            or number.casefold() not in inventory.get(reference_key, set())
            or len(assigned_nets) != 1
        ):
            continue

        symbol_reference, symbol = symbol_record
        net = next(iter(assigned_nets))
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{pin}: NC-named pin is assigned to {net}",
                message=(
                    f"The fitted {symbol_reference} pin has native function text exactly 'NC' "
                    f"and is assigned to net {net!r}. Review the component-specific pinout: "
                    "NC may mean no internal connection, a do-not-connect pin, or another "
                    "vendor-defined role. Function text alone does not establish the required "
                    "connection, and a schematic netlist does not prove PCB copper continuity."
                ),
                evidence={
                    "component_pin": (pin,),
                    "native_symbol": (symbol,),
                    "native_symbol_function": (function,),
                    "assigned_net": (net,),
                    "native_netlist_sha256": (native_netlist_sha256,),
                },
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
