"""Synthetic exact-symbol connector peers with numeric-only pin functions."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def numeric_open_connector_peers(
    *,
    references: tuple[str, ...] = ("J1", "J2", "J3"),
    open_references: tuple[str, ...] = ("J3",),
    dnp_references: tuple[str, ...] = (),
    anchor_nets: tuple[str, ...] | None = None,
) -> NetlistContract:
    """Build full-inventory peers, one common anchor, and a numeric open outlier."""
    anchor_nets = anchor_nets or ("+3V3",) * len(references)
    nets: dict[str, tuple[str, ...]] = {}
    for reference, net in zip(references, anchor_nets, strict=True):
        nets[net] = (*nets.get(net, ()), f"{reference}.1")
    connected_targets = tuple(
        reference for reference in references if reference not in open_references
    )
    if connected_targets:
        nets["GND"] = tuple(f"{reference}.2" for reference in connected_targets)
    for index, reference in enumerate(references, start=1):
        nets[f"PORT_{index}"] = (f"{reference}.3",)
    return NetlistContract(
        components={
            reference: ComponentContract(
                value="Conn_01x03",
                footprint="Connector_Generic:Conn_01x03",
            )
            for reference in references
        },
        nets=nets,
        dnp_components=dnp_references,
        component_symbols={reference: "Connector_Generic:Conn_01x03" for reference in references},
        component_pin_numbers={reference: ("1", "2", "3") for reference in references},
        pin_functions={
            f"{reference}.{number}": number
            for reference in references
            for number in ("1", "2", "3")
        },
        pin_electrical_types={
            f"{reference}.{number}": "passive"
            for reference in references
            for number in ("1", "2", "3")
        },
    )


def numeric_open_connector_part_id_aliases(
    *,
    open_references: tuple[str, ...] = ("J3",),
    part_ids: tuple[str | None, ...] = ("SYNTHETIC-CONNECTOR-PEER",) * 3,
    anchor_nets: tuple[str, ...] = ("+3V3",) * 3,
    dnp_references: tuple[str, ...] = (),
) -> NetlistContract:
    """Build numeric-only aliases whose shared PART_ID spans two symbols."""
    references = ("J1", "J2", "J3")
    source = numeric_open_connector_peers(
        references=references,
        open_references=open_references,
        anchor_nets=anchor_nets,
        dnp_references=dnp_references,
    )
    components = {
        reference: source.components[reference].model_copy(update={"part_id": part_id})
        for reference, part_id in zip(references, part_ids, strict=True)
    }
    return source.model_copy(
        update={
            "components": components,
            "component_symbols": {
                "J1": "Connector_Alias_A",
                "J2": "Connector_Alias_A",
                "J3": "Connector_Alias_B",
            },
        }
    )


def numeric_peer_open_fixture_contracts() -> dict[str, NetlistContract]:
    """Mirror every numeric-peer native source in the hosted fixture lane."""
    two_peer_metadata = {
        "J1": "Lint:PeerPowerPort",
        "J2": "Lint:PeerPowerPort",
    }
    alias_metadata = {
        **two_peer_metadata,
        "J3": "Lint:PeerPowerPortAlt",
    }
    divergent_alias_metadata = {
        "J1": "Lint:PeerPowerPort",
        "J2": "Lint:PeerPowerPortAlt",
        "J3": "Lint:PeerPowerPortAlt",
    }
    return {
        "numeric-peer-open-fault": _numeric_peer_native_contract(
            two_peer_metadata,
            assignments={"J1.1": "+5V", "J1.2": "GND", "J2.2": "GND"},
        ),
        "numeric-peer-open-control": _numeric_peer_native_contract(
            two_peer_metadata,
            assignments={
                "J1.1": "+5V",
                "J1.2": "GND",
                "J2.1": "+5V",
                "J2.2": "GND",
            },
        ),
        "numeric-peer-open-no-connect-ambiguity": _numeric_peer_native_contract(
            two_peer_metadata,
            assignments={"J1.1": "+5V", "J1.2": "GND", "J2.2": "GND"},
        ),
        "numeric-peer-open-part-id-fault": _numeric_peer_native_contract(
            alias_metadata,
            assignments={
                "J1.1": "+5V",
                "J1.2": "GND",
                "J2.1": "+5V",
                "J2.2": "GND",
                "J3.2": "GND",
            },
            part_id="SYNTHETIC-NUMERIC-PEER",
        ),
        "numeric-peer-open-part-id-control": _numeric_peer_native_contract(
            alias_metadata,
            assignments={
                "J1.1": "+5V",
                "J1.2": "GND",
                "J2.1": "+5V",
                "J2.2": "GND",
                "J3.1": "+5V",
                "J3.2": "GND",
            },
            part_id="SYNTHETIC-NUMERIC-PEER",
        ),
        "numeric-peer-part-id-assignment-outlier-fault": _numeric_peer_native_contract(
            alias_metadata,
            assignments={
                "J1.1": "+5V",
                "J1.2": "GND",
                "J2.1": "+5V",
                "J2.2": "GND",
                "J3.1": "+3V3",
                "J3.2": "GND",
            },
            part_id="SYNTHETIC-NUMERIC-PEER",
        ),
        "numeric-peer-part-id-assignment-divergence-fault": _numeric_peer_native_contract(
            divergent_alias_metadata,
            assignments={
                "J1.1": "+5V",
                "J1.2": "GND",
                "J2.1": "+3V3",
                "J2.2": "GND",
                "J3.2": "GND",
            },
            part_id="SYNTHETIC-NUMERIC-PEER",
            dnp_references=("J3",),
        ),
    }


def _numeric_peer_native_contract(
    component_symbols: dict[str, str],
    *,
    assignments: dict[str, str],
    part_id: str | None = None,
    dnp_references: tuple[str, ...] = (),
) -> NetlistContract:
    """Build one typed projection from the numeric-peer native schematic."""
    references = tuple(component_symbols)
    components = {
        reference: ComponentContract(
            value="Synthetic numeric peer",
            footprint="Synthetic:NumericPeer",
            part_id=part_id,
        )
        for reference in references
    }
    nets: dict[str, tuple[str, ...]] = {}
    for pin, net in assignments.items():
        nets[net] = (*nets.get(net, ()), pin)
    open_pins = tuple(
        f"{reference}.{number}"
        for reference in references
        if reference not in dnp_references
        for number in ("1", "2")
        if f"{reference}.{number}" not in assignments
    )
    return NetlistContract(
        components=components,
        nets=nets,
        unconnected_nets={f"unconnected-({pin.replace('.', '-')})": (pin,) for pin in open_pins},
        dnp_components=dnp_references,
        component_symbols=component_symbols,
        component_pin_numbers={reference: ("1", "2") for reference in references},
        pin_functions={f"{reference}.1": "1" for reference in references}
        | {f"{reference}.2": "GND" for reference in references},
        pin_electrical_types={
            f"{reference}.{number}": "passive" for reference in references for number in ("1", "2")
        },
    )
