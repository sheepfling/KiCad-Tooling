"""Synthetic native snapshot and requirement builders for thermal-via coverage tests."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaMap,
    PcbThermalViaRequirement,
)

BOARD_SHA256 = sha256(b"synthetic thermal-via board").hexdigest()
NETLIST_SHA256 = sha256(b"synthetic thermal-via netlist").hexdigest()
FOOTPRINT = "Synthetic:ThermalPad"
PAD_POSITION_NM = (20_000_000, 20_000_000)
COPPER_STACK = ("F.Cu", "B.Cu")


def requirement(
    *,
    minimum: int = 2,
    radius_um: int = 1_000,
    pad: str = "U1.1",
    reference: str = "U1",
    footprint: str = FOOTPRINT,
    net: str = "PGND",
    copper_stack: tuple[str, ...] = COPPER_STACK,
    requirement_id: str = "u1-thermal-pad",
) -> PcbThermalViaRequirement:
    return PcbThermalViaRequirement(
        id=requirement_id,
        basis="Synthetic requirement to verify exact native connected-via coverage.",
        reference=reference,
        footprint=footprint,
        pad=pad,
        net=net,
        minimum_connected_through_vias=minimum,
        radius_um=radius_um,
        copper_stack=copper_stack,
    )


def thermal_map(*items: PcbThermalViaRequirement) -> PcbThermalViaMap:
    return PcbThermalViaMap(
        basis="Synthetic project-authored thermal-pad via expectation.",
        requirements=items or (requirement(),),
    )


def netlist(*, pad_net: str = "PGND", pad: str = "U1.1", footprint: str = FOOTPRINT):
    reference, _separator, pin_number = pad.rpartition(".")
    return NetlistContract(
        components={reference: ComponentContract(value="Synthetic component", footprint=footprint)},
        nets={pad_net: (pad,)},
        component_pin_numbers={reference: (pin_number,)},
    )


def _via(
    ordinal: int,
    *,
    offset_nm: tuple[int, int],
    kind: str = "through",
    net: str | None = "PGND",
    start_layer: str = "F.Cu",
    end_layer: str = "B.Cu",
    multiplicity: int = 1,
) -> PcbViaObservation:
    return PcbViaObservation(
        id=sha256(f"synthetic via {ordinal}".encode()).hexdigest(),
        net=net,
        x_nm=PAD_POSITION_NM[0] + offset_nm[0],
        y_nm=PAD_POSITION_NM[1] + offset_nm[1],
        start_layer=start_layer,
        end_layer=end_layer,
        diameter_nm=600_000,
        drill_nm=300_000,
        kind=kind,
        multiplicity=multiplicity,
    )


def snapshot(
    *,
    connected_offsets_nm: tuple[tuple[int, int], ...] = ((500_000, 0), (-500_000, 0)),
    unconnected_offsets_nm: tuple[tuple[int, int], ...] = (),
    via_kind: str = "through",
    start_layer: str = "F.Cu",
    end_layer: str = "B.Cu",
    pad_net: str | None = "PGND",
    dnp: bool = False,
    footprint: str = FOOTPRINT,
    pad: str = "U1.1",
    copper_stack: tuple[str, ...] = COPPER_STACK,
) -> PcbConnectivitySnapshot:
    connected = tuple(
        _via(
            index,
            offset_nm=offset,
            kind=via_kind,
            net=pad_net,
            start_layer=start_layer,
            end_layer=end_layer,
        )
        for index, offset in enumerate(connected_offsets_nm)
    )
    unconnected = tuple(
        _via(
            index + len(connected),
            offset_nm=offset,
            net=pad_net,
            start_layer=start_layer,
            end_layer=end_layer,
        )
        for index, offset in enumerate(unconnected_offsets_nm)
    )
    vias = connected + unconnected
    reference = pad.rpartition(".")[0]
    return PcbConnectivitySnapshot(
        schema_version="14",
        board_sha256=BOARD_SHA256,
        kicad_version="10.0.5",
        image=(
            "ghcr.io/kicad/kicad:10.0.5@sha256:"
            "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
        ),
        probe_sha256=sha256(b"synthetic exact native PCB probe").hexdigest(),
        zones_refilled=True,
        pads=(
            PcbPadConnectivityObservation(
                pad=pad,
                net=pad_net,
                footprint=footprint,
                dnp=dnp,
                connected_pads=(pad,),
                connected_zones=(),
                connected_islands=(),
                connected_vias=tuple(item.id for item in connected),
                positions_nm=(PAD_POSITION_NM,),
                physical_count=1,
            ),
        ),
        net_ties=(),
        zones=(),
        vias=vias,
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=(),
        copper_layers=copper_stack,
        rule_areas=(),
        footprints=(
            PcbFootprintPlacementObservation(
                reference=reference,
                footprint=footprint,
                dnp=dnp,
                value="Synthetic thermal pad component",
                position_nm=PAD_POSITION_NM,
                orientation_microdegrees=0,
                side="F.Cu",
            ),
        ),
        touch_pad_clearance_observations=(),
        touch_pad_clearance_requests_sha256=None,
    )


def source_evidence(
    observed: PcbConnectivitySnapshot | None = None,
) -> PcbGeometrySourceEvidence:
    actual = observed or snapshot()
    return PcbGeometrySourceEvidence(
        board_path="projects/synthetic/board.kicad_pcb",
        board_sha256=actual.board_sha256,
        snapshot_relative_path="build/design-lint/synthetic-thermal-vias/snapshot.json",
        snapshot_path=Path("build/design-lint/synthetic-thermal-vias/snapshot.json"),
        snapshot_sha256=sha256(actual.model_dump_json().encode()).hexdigest(),
        probe_sha256=actual.probe_sha256,
        snapshot=actual,
        command=CommandEvidence(
            argv=("kicad-cli", "pcb", "export", "netlist"),
            started_utc="2026-12-13T00:00:00Z",
            returncode=0,
        ),
        command_path=Path("build/design-lint/synthetic-thermal-vias/native.command.json"),
        command_sha256=sha256(b"synthetic command receipt").hexdigest(),
    )
