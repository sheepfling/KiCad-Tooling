"""Screen fitted external component fanout on reviewed schematic nets."""

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    ambiguous_native_pins,
    contradictory_native_pins,
    netlist_pin_net_assignments,
)


def excessive_external_references(
    index: Mapping[str, set[tuple[str, str]]],
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    maximum: int | None,
) -> tuple[str, ...]:
    """Report distinct fitted references above the authored inclusive ceiling."""
    if maximum is None:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    return tuple(
        f"{pin} on {net} reaches external references {sorted(references)}; maximum {maximum}"
        for pin, net in sorted(assignments.items())
        if len(references := {ref for ref, _ in index.get(net, ())} - own) > maximum
    )


def excessive_external_pins(
    index: Mapping[str, set[tuple[str, str]]],
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    maximum: int | None,
) -> tuple[str, ...]:
    """Report distinct fitted external pins above the reviewed inclusive ceiling."""
    if maximum is None:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    return tuple(
        f"{pin} on {net} reaches external pins {sorted(pins)}; maximum {maximum}"
        for pin, net in sorted(assignments.items())
        if len(pins := {peer for ref, peer in index.get(net, ()) if ref not in own}) > maximum
    )


def insufficient_external_pins(
    index: Mapping[str, set[tuple[str, str]]],
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    minimum: int | None,
) -> tuple[str, ...]:
    """Require distinct fitted external pins on each assigned net."""
    if minimum is None:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    return tuple(
        f"{pin} on {net} reaches {len(peers)} external pins; minimum {minimum}"
        for pin, net in sorted(assignments.items())
        if len(peers := {peer for ref, peer in index.get(net, ()) if ref not in own}) < minimum
    )


def uncertain_external_references(
    observed: NetlistContract, assignments: Mapping[str, str], rule_pins: tuple[str, ...]
) -> tuple[str, ...]:
    """Identify native net members whose physical identity cannot be established."""
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    inventory_refs = {ref.casefold() for ref in observed.component_pin_numbers}
    invalid_inventories = {
        ref
        for ref in inventory_refs
        if ref not in inventories
        or len({number.casefold() for number in inventories[ref]}) != len(inventories[ref])
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    ambiguous = (
        ambiguous_native_pin_spellings(observed)
        | ambiguous_native_pins(observed)
        | contradictory_native_pins(observed)
        | {pin for pin, nets in netlist_pin_net_assignments(observed).items() if len(nets) != 1}
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.strip().casefold() == "no_connect"
        }
    )
    nets = set(assignments.values())
    return tuple(
        sorted(
            {
                pin
                for net, pins in observed.nets.items()
                if net in nets
                for pin in pins
                if (ref := pin.rpartition(".")[0].casefold()) not in own | dnp
                and not symbols.get(ref, "").casefold().startswith("power:")
                and (
                    ref not in components
                    or ref not in symbols
                    or ref not in inventories
                    or ref in invalid_inventories
                    or pin.casefold() in ambiguous
                    or (
                        ref in inventories
                        and pin.rpartition(".")[2].casefold()
                        not in {number.casefold() for number in inventories[ref]}
                    )
                )
            }
        )
    )
