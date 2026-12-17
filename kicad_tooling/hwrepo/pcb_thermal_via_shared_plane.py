"""Compare direct filled-island contact for explicitly mapped thermal peers."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import model_validator

from .model_primitives import NetName, Reference, StrictModel
from .pcb_connectivity_observations import PcbZoneIslandIdentity
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class ThermalPlanePeerObservation(StrictModel):
    """One peer's fitted net and direct filled-island contact evidence."""

    pad: Reference
    observed_net: NetName | None
    schematic_net: NetName | None
    dnp: bool | None
    shared_layers: tuple[str, ...]
    shared_islands: tuple[PcbZoneIslandIdentity, ...] = ()

    @model_validator(mode="after")
    def unique_layers(self) -> ThermalPlanePeerObservation:
        if len({layer.casefold() for layer in self.shared_layers}) != len(self.shared_layers):
            raise ValueError("Thermal plane peer layers must be unique")
        keys = {
            (item.uuid.casefold(), item.layer.casefold(), item.island_index)
            for item in self.shared_islands
        }
        if len(keys) != len(self.shared_islands) or {key[1] for key in keys} != {
            layer.casefold() for layer in self.shared_layers
        }:
            raise ValueError("Thermal plane peer layers must match unique shared islands")
        return self


def common_thermal_plane_layers(peers: tuple[ThermalPlanePeerObservation, ...]) -> set[str]:
    """Return layers with one exact island shared by every mapped peer."""
    if not peers:
        return set()
    keys = [
        {
            (item.uuid.casefold(), item.layer.casefold(), item.island_index)
            for item in peer.shared_islands
        }
        for peer in peers
    ]
    common = keys[0].intersection(*keys[1:])
    return {key[1] for key in common}


def shared_plane_peers(
    pads: tuple[str, ...],
    target_islands: tuple[PcbZoneIslandIdentity, ...],
    snapshot: PcbConnectivitySnapshot,
    schematic_nets: Mapping[tuple[str, str], str | None],
    net: str,
) -> tuple[ThermalPlanePeerObservation, ...]:
    """Identify exact shared zone/layer/island identities for each requested peer."""
    target = {
        (item.uuid.casefold(), item.layer.casefold(), item.island_index) for item in target_islands
    }
    observations: list[ThermalPlanePeerObservation] = []
    for name in pads:
        matches = [pad for pad in snapshot.pads if pad.pad.casefold() == name.casefold()]
        pad = matches[0] if len(matches) == 1 else None
        reference, _, number = name.rpartition(".")
        schematic_net = schematic_nets.get((reference.casefold(), number))
        layers: tuple[str, ...] = ()
        islands: tuple[PcbZoneIslandIdentity, ...] = ()
        if pad is not None and pad.net == net and not pad.dnp and schematic_net == net:
            islands = tuple(
                sorted(
                    (
                        island
                        for island in pad.connected_islands
                        if (island.uuid.casefold(), island.layer.casefold(), island.island_index)
                        in target
                    ),
                    key=lambda item: (
                        item.uuid.casefold(),
                        item.layer.casefold(),
                        item.island_index,
                    ),
                )
            )
            layers = tuple(sorted({island.layer for island in islands}, key=str.casefold))
        observations.append(
            ThermalPlanePeerObservation(
                pad=name,
                observed_net=None if pad is None else pad.net,
                schematic_net=schematic_net,
                dnp=None if pad is None else pad.dnp,
                shared_layers=layers,
                shared_islands=islands,
            )
        )
    return tuple(observations)
