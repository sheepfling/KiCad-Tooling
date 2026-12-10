"""Exact-version native fixtures for mapped thermal-pad via coverage."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
    native_pcb_command_matches,
)
from .hwrepo.pcb_thermal_via_models import (
    PcbThermalViaLayerRequirement,
    PcbThermalViaMap,
    PcbThermalViaRequirement,
    thermal_via_pad_copper_request_set,
)
from .hwrepo.pcb_thermal_vias import pcb_thermal_via_entries
from .hwrepo.project_models import ProjectConfig


def pcb_thermal_via_fixture_lane(root: Path, *, project: str, image: str, log: HostedLog) -> None:
    """Measure a synthetic pad/via fault and control twice with the pinned image."""
    root = root.resolve()
    config: ProjectConfig = selected_config(root, project)
    if config.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Thermal-via fixtures do not cover KiCad {config.kicad_version}")
    fixture_root = Path(__file__).resolve().parent / "hwrepo/fixtures"
    scratch = Path(
        tempfile.mkdtemp(prefix=f"pcb-thermal-vias-{project}-", dir=log.directory.resolve())
    )
    relative_project = scratch.relative_to(root) / "thermal-via.kicad_pro"
    board = root / relative_project.with_suffix(".kicad_pcb")
    shutil.copyfile(fixture_root / "pcb-thermal-via-pad.kicad_pcb", board)
    board_sha256 = digest(board)
    fixture_config = config.model_copy(update={"project": relative_project.as_posix()})
    requirement = PcbThermalViaRequirement(
        id="synthetic-native-pad-vias",
        basis="Synthetic native regression threshold; not thermal guidance",
        pad="U1.1",
        footprint="Synthetic:QFN_Thermal",
        net="GND",
        maximum_center_distance_um=2_000,
        required_layer_spans=(
            PcbThermalViaLayerRequirement(
                start_layer="F.Cu",
                end_layer="B.Cu",
                minimum_vias=6,
            ),
        ),
    )
    fault_map = PcbThermalViaMap(
        basis="Synthetic native via-count fault/control",
        requirements=(requirement,),
    )
    control_map = fault_map.model_copy(
        update={
            "requirements": (
                requirement.model_copy(
                    update={
                        "required_layer_spans": (
                            PcbThermalViaLayerRequirement(
                                start_layer="F.Cu",
                                end_layer="B.Cu",
                                minimum_vias=5,
                            ),
                        )
                    }
                ),
            )
        }
    )
    size_fault_requirement = requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=4,
                    minimum_diameter_um=601,
                    minimum_drill_um=301,
                ),
            )
        }
    )
    size_control_requirement = size_fault_requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=4,
                    minimum_diameter_um=600,
                    minimum_drill_um=300,
                ),
            )
        }
    )
    size_fault_map = fault_map.model_copy(update={"requirements": (size_fault_requirement,)})
    size_control_map = fault_map.model_copy(update={"requirements": (size_control_requirement,)})
    pad_copper_fault_requirement = requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=5,
                    minimum_vias_inside_pad_copper=5,
                ),
            )
        }
    )
    pad_copper_control_requirement = pad_copper_fault_requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=5,
                    minimum_vias_inside_pad_copper=4,
                ),
            )
        }
    )
    pad_copper_fault_map = fault_map.model_copy(
        update={"requirements": (pad_copper_fault_requirement,)}
    )
    pad_copper_control_map = fault_map.model_copy(
        update={"requirements": (pad_copper_control_requirement,)}
    )
    fully_contained_fault_requirement = requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=4,
                    minimum_vias_inside_pad_copper=4,
                    minimum_vias_fully_contained_in_pad_copper=4,
                ),
            )
        }
    )
    fully_contained_control_requirement = fully_contained_fault_requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=4,
                    minimum_vias_inside_pad_copper=4,
                    minimum_vias_fully_contained_in_pad_copper=3,
                ),
            )
        }
    )
    fully_contained_fault_map = fault_map.model_copy(
        update={"requirements": (fully_contained_fault_requirement,)}
    )
    fully_contained_control_map = fault_map.model_copy(
        update={"requirements": (fully_contained_control_requirement,)}
    )
    edge_margin_fault_requirement = fully_contained_fault_requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=5,
                    minimum_vias_inside_pad_copper=4,
                    minimum_vias_fully_contained_in_pad_copper=2,
                    minimum_via_copper_edge_margin_um=701,
                ),
            )
        }
    )
    edge_margin_control_requirement = edge_margin_fault_requirement.model_copy(
        update={
            "required_layer_spans": (
                PcbThermalViaLayerRequirement(
                    start_layer="F.Cu",
                    end_layer="B.Cu",
                    minimum_vias=5,
                    minimum_vias_inside_pad_copper=4,
                    minimum_vias_fully_contained_in_pad_copper=2,
                    minimum_via_copper_edge_margin_um=700,
                ),
            )
        }
    )
    edge_margin_fault_map = fault_map.model_copy(
        update={"requirements": (edge_margin_fault_requirement,)}
    )
    edge_margin_control_map = fault_map.model_copy(
        update={"requirements": (edge_margin_control_requirement,)}
    )
    pad_copper_requests = thermal_via_pad_copper_request_set(pad_copper_fault_map)
    if pad_copper_requests is None:
        raise ValueError("Native pad-copper fixture did not create its requested geometry probe")
    retained_snapshot = None
    retained_results = None
    for repeat in ("first", "repeat"):
        receipt = scratch / f"receipt-{repeat}"
        command, snapshot = capture_native_pcb_connectivity(
            root,
            fixture_config,
            receipt,
            thermal_via_pad_copper_requests=pad_copper_requests,
        )
        if command.returncode != 0 or command.error is not None:
            raise ValueError(
                f"Native PCB thermal-via fixture failed: {command.stderr or command.error}"
            )
        if not native_pcb_command_matches(
            command,
            fixture_config,
            thermal_via_pad_copper_probes=True,
        ):
            raise ValueError("Thermal-via fixture did not use the reviewed pinned KiCad command")
        if snapshot is None:
            raise ValueError("Native thermal-via fixture returned no PCB snapshot")
        if (
            int(snapshot.schema_version) < 7
            or snapshot.board_sha256 != board_sha256
            or snapshot.kicad_version != config.kicad_version
            or snapshot.image != config.image
            or snapshot.probe_sha256 != expected_probe_sha256()
            or not snapshot.zones_refilled
            or tuple(item.casefold() for item in snapshot.copper_layers) != ("f.cu", "b.cu")
        ):
            raise ValueError("Native via evidence is not bound to the exact board, stack, and tool")
        pad = next((item for item in snapshot.pads if item.pad.casefold() == "u1.1"), None)
        if pad is None or len(snapshot.vias) != 5 or len(pad.connected_vias) != 5:
            raise ValueError("Native fixture must expose exactly five vias connected to U1.1")
        via_by_id = {item.id: item for item in snapshot.vias}
        if any(
            via_by_id[item].net != "GND"
            or {via_by_id[item].start_layer.casefold(), via_by_id[item].end_layer.casefold()}
            != {"f.cu", "b.cu"}
            for item in pad.connected_vias
        ):
            raise ValueError("Native fixture vias do not match the expected connected layer span")
        if any(
            via_by_id[item].diameter_nm != 600_000 or via_by_id[item].drill_nm != 300_000
            for item in pad.connected_vias
        ):
            raise ValueError("Native fixture vias do not match the reviewed dimension fixture")
        (fault_entry,) = pcb_thermal_via_entries(fault_map, snapshot)
        (control_entry,) = pcb_thermal_via_entries(control_map, snapshot)
        (size_fault_entry,) = pcb_thermal_via_entries(size_fault_map, snapshot)
        (size_control_entry,) = pcb_thermal_via_entries(size_control_map, snapshot)
        if (
            fault_entry.status != "INCOMPLETE"
            or control_entry.status != "COMPLETE"
            or size_fault_entry.status != "INCOMPLETE"
            or size_control_entry.status != "COMPLETE"
        ):
            raise ValueError(
                "Native thermal-via count and size faults/controls did not separate: "
                f"count={fault_entry.status}/{control_entry.status}, "
                f"size={size_fault_entry.status}/{size_control_entry.status}"
            )
        (pad_copper_fault_entry,) = pcb_thermal_via_entries(pad_copper_fault_map, snapshot)
        (pad_copper_control_entry,) = pcb_thermal_via_entries(pad_copper_control_map, snapshot)
        (fully_contained_fault_entry,) = pcb_thermal_via_entries(
            fully_contained_fault_map, snapshot
        )
        (fully_contained_control_entry,) = pcb_thermal_via_entries(
            fully_contained_control_map, snapshot
        )
        (edge_margin_fault_entry,) = pcb_thermal_via_entries(edge_margin_fault_map, snapshot)
        (edge_margin_control_entry,) = pcb_thermal_via_entries(edge_margin_control_map, snapshot)
        if (
            pad_copper_fault_entry.status != "INCOMPLETE"
            or pad_copper_control_entry.status != "COMPLETE"
        ):
            raise ValueError(
                "Native thermal-via pad-copper fault/control did not separate: "
                f"{pad_copper_fault_entry.status}/{pad_copper_control_entry.status}"
            )
        if (
            fully_contained_fault_entry.status != "INCOMPLETE"
            or fully_contained_control_entry.status != "COMPLETE"
        ):
            raise ValueError(
                "Native full-copper-containment fault/control did not separate: "
                f"{fully_contained_fault_entry.status}/{fully_contained_control_entry.status}"
            )
        if (
            edge_margin_fault_entry.status != "INCOMPLETE"
            or edge_margin_control_entry.status != "COMPLETE"
        ):
            raise ValueError(
                "Native thermal-via edge-margin fault/control did not separate: "
                f"{edge_margin_fault_entry.status}/{edge_margin_control_entry.status}"
            )
        if len(snapshot.thermal_via_pad_copper_observations) != 1:
            raise ValueError("Native fixture omitted its exact pad-copper observation")
        shape_measurements = snapshot.thermal_via_pad_copper_observations[0].via_observations
        if len(shape_measurements) != 5:
            raise ValueError("Native fixture did not measure all five mapped via copper shapes")
        outside_center_count = sum(not item.center_inside_pad_copper for item in shape_measurements)
        contained_count = sum(
            item.copper_fully_contained_in_pad_copper is True for item in shape_measurements
        )
        edge_measurements = [
            item
            for item in shape_measurements
            if item.via_id
            == min(
                (via.id for via in snapshot.vias if via.x_nm == 11_500_000),
                default="",
            )
        ]
        tangent_measurements = [
            item
            for item in shape_measurements
            if item.via_id
            == min(
                (via.id for via in snapshot.vias if via.x_nm == 11_200_000),
                default="",
            )
        ]
        if (
            outside_center_count != 1
            or contained_count != 3
            or len(edge_measurements) != 1
            or not edge_measurements[0].center_inside_pad_copper
            or edge_measurements[0].copper_fully_contained_in_pad_copper is not False
            or len(tangent_measurements) != 1
            or not tangent_measurements[0].center_inside_pad_copper
            or tangent_measurements[0].copper_fully_contained_in_pad_copper is not True
        ):
            raise ValueError(
                "Native fixture must contain exactly one via center outside pad copper"
            )
        measured_clearances = {
            via_by_id[item.via_id].x_nm: item.via_copper_edge_clearance_nm
            for item in shape_measurements
        }
        if measured_clearances != {
            9_500_000: 700_000,
            10_500_000: 700_000,
            11_200_000: 0,
            11_500_000: None,
            11_600_000: None,
        }:
            raise ValueError(
                "Native fixture did not preserve exact edge margins, tangency, and non-containment"
            )
        result = (
            fault_entry,
            control_entry,
            size_fault_entry,
            size_control_entry,
            pad_copper_fault_entry,
            pad_copper_control_entry,
            fully_contained_fault_entry,
            fully_contained_control_entry,
            edge_margin_fault_entry,
            edge_margin_control_entry,
        )
        if retained_snapshot is None:
            retained_snapshot, retained_results = snapshot, result
        elif retained_snapshot != snapshot or retained_results != result:
            raise ValueError("Repeated native thermal-via evidence changed for identical inputs")
    if retained_results is None:
        raise ValueError("Native thermal-via results were not retained")
    (
        fault_entry,
        control_entry,
        size_fault_entry,
        size_control_entry,
        pad_copper_fault_entry,
        pad_copper_control_entry,
        fully_contained_fault_entry,
        fully_contained_control_entry,
        edge_margin_fault_entry,
        edge_margin_control_entry,
    ) = retained_results
    log.event(
        "pcb-thermal-via-fixture/pad-count",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        board_sha256=board_sha256,
        connected_vias=len(fault_entry.measurements),
        observed_via_diameter_nm=600_000,
        observed_via_drill_nm=300_000,
        fault_minimum=6,
        control_minimum=5,
        fault_status=fault_entry.status,
        control_status=control_entry.status,
        size_fault_minimum_diameter_um=601,
        size_fault_minimum_drill_um=301,
        size_control_minimum_diameter_um=600,
        size_control_minimum_drill_um=300,
        size_fault_status=size_fault_entry.status,
        size_control_status=size_control_entry.status,
        pad_copper_fault_minimum=5,
        pad_copper_control_minimum=4,
        pad_copper_fault_status=pad_copper_fault_entry.status,
        pad_copper_control_status=pad_copper_control_entry.status,
        pad_copper_outside_center_count=1,
        fully_contained_fault_minimum=4,
        fully_contained_control_minimum=3,
        fully_contained_fault_status=fully_contained_fault_entry.status,
        fully_contained_control_status=fully_contained_control_entry.status,
        pad_copper_fully_contained_count=3,
        edge_margin_fault_um=701,
        edge_margin_fault_status=edge_margin_fault_entry.status,
        edge_margin_control_um=700,
        edge_margin_control_status=edge_margin_control_entry.status,
        edge_margin_native_via_count=2,
        native_snapshot_schema=snapshot.schema_version,
        repeatable="true",
        receipt=(scratch.relative_to(root) / "receipt-first").as_posix(),
    )
