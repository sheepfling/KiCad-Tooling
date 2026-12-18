"""Find assigned PCB pads absent from a complete native symbol pin inventory."""

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_net_models import PcbSchematicBoardPadNetMismatch


def unexpected_assigned_board_pads(
    netlist: NetlistContract, snapshot: PcbConnectivitySnapshot
) -> tuple[PcbSchematicBoardPadNetMismatch, ...]:
    """Require matching footprints and unambiguous inventories before reporting."""
    inventories = casefolded_unique_index(netlist.component_pin_numbers)
    components = casefolded_unique_index(netlist.components)
    complete = {ref.casefold() for ref in netlist.complete_symbol_inventories}
    footprints = casefolded_unique_index({item.reference: item for item in snapshot.footprints})
    assigned = {
        pin.casefold()
        for pins in (*netlist.nets.values(), *netlist.unconnected_nets.values())
        for pin in pins
    }
    results: list[PcbSchematicBoardPadNetMismatch] = []
    for pad in sorted(snapshot.pads, key=lambda item: item.pad.casefold()):
        ref, _, number = pad.pad.rpartition(".")
        key = ref.casefold()
        component, footprint, numbers = (
            components.get(key),
            footprints.get(key),
            inventories.get(key),
        )
        if (
            pad.net is None
            or key not in complete
            or component is None
            or footprint is None
            or not component.footprint.strip()
            or component.footprint.strip() != footprint.footprint.strip()
            or not numbers
            or len({n.casefold() for n in numbers}) != len(numbers)
        ):
            continue
        known_number = number.casefold() in {n.casefold() for n in numbers}
        if known_number and pad.pad.casefold() in assigned:
            continue
        results.append(
            PcbSchematicBoardPadNetMismatch(
                reference=ref,
                pin=number,
                mismatch="board_pad_without_schematic_assignment"
                if known_number
                else "board_pad_without_schematic_pin",
                schematic_net=None,
                board_net=pad.net,
            )
        )
    return tuple(results)
