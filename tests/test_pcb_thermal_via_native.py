"""Exact-version native verification of connected thermal-via coverage."""

from __future__ import annotations

import os
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach import pinned_image
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbValidationContract,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
    native_pcb_command_matches,
)
from kicad_tooling.hwrepo.pcb_thermal_via_aspect import ThermalViaAspectLimit
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaMap,
    PcbThermalViaRequirement,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from tests.thermal_via_native_layer_support import check_native_layer_dimensions

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

FIXTURE_DIR = Path(__file__).parent / "fixtures/design_lint/pcb-thermal-via"
NATIVE_IMAGES = (
    (
        "10.0.0",
        (
            "ghcr.io/kicad/kicad:10.0.0@sha256:"
            "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3"
        ),
    ),
    (
        "10.0.5",
        (
            "ghcr.io/kicad/kicad:10.0.5@sha256:"
            "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
        ),
    ),
)


def _authored_map() -> PcbThermalViaMap:
    return PcbThermalViaMap(
        basis="Synthetic native ground-pad through-via fault and valid control.",
        requirements=(
            PcbThermalViaRequirement(
                id="u1-ground-pad-return-vias",
                basis="The synthetic control includes two ground return vias inside 2 mm.",
                reference="U1",
                footprint="Synthetic:IC_QFN",
                pad="U1.2",
                net="GND",
                minimum_connected_through_vias=2,
                radius_um=2_000,
                copper_stack=("F.Cu", "B.Cu"),
            ),
        ),
    )


def _netlist() -> NetlistContract:
    return NetlistContract(
        components={"U1": ComponentContract(value="SyntheticIC", footprint="Synthetic:IC_QFN")},
        nets={"GND": ("U1.2",), "VDD": ("U1.1",)},
        component_pin_numbers={"U1": ("1", "2")},
    )


def _project_config(
    expected_version: str,
    image: str,
) -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id=f"synthetic-thermal-via-{expected_version}",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id=f"kicad-{expected_version}",
        kicad_version=expected_version,
        image=image,
        project="projects/synthetic/kicad/board.kicad_pro",
        source_roots=("projects/synthetic",),
        required_inputs=("projects/synthetic/kicad/board.kicad_pcb",),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )


@pytest.mark.parametrize(("expected_version", "image"), NATIVE_IMAGES, ids=lambda value: value)
def test_native_connected_via_count_detects_fault_and_accepts_control(
    tmp_path: Path,
    expected_version: str,
    image: str,
) -> None:
    root = tmp_path / "project"
    board_relative = Path("projects/synthetic/kicad/board.kicad_pcb")
    board = root / board_relative
    board.parent.mkdir(parents=True)
    project_path = root / "projects/synthetic/kicad/board.kicad_pro"
    project_path.write_text("{}\n", encoding="utf-8")
    authored = _authored_map()
    netlist = _netlist()

    for case, expected_vias, expected_status in (
        ("fault", 1, "INCOMPLETE"),
        ("control", 2, "COMPLETE"),
        ("direct-plane", 2, "COMPLETE"),
    ):
        board.write_bytes((FIXTURE_DIR / f"{case}.kicad_pcb").read_bytes())
        config = _project_config(expected_version, image)
        output = root / "build/tests/thermal-via" / expected_version / case
        command, snapshot = capture_native_pcb_connectivity(root, config, output)

        assert command.returncode == 0, command.stderr or command.error
        assert snapshot is not None
        assert snapshot.kicad_version == expected_version
        assert snapshot.image == pinned_image(image)
        assert snapshot.probe_sha256 == expected_probe_sha256()
        assert native_pcb_command_matches(command, config)
        (pad,) = (item for item in snapshot.pads if item.pad == "U1.2")
        assert len(pad.connected_vias) == expected_vias

        snapshot_path = output / "snapshot.json"
        command_path = output / "native.command.json"
        assert snapshot_path.is_file()
        assert command_path.is_file()
        evidence = PcbGeometrySourceEvidence(
            board_path=board_relative.as_posix(),
            board_sha256=snapshot.board_sha256,
            snapshot_relative_path=snapshot_path.relative_to(root).as_posix(),
            snapshot_path=snapshot_path,
            snapshot_sha256=digest(snapshot_path),
            probe_sha256=snapshot.probe_sha256,
            snapshot=snapshot,
            command=command,
            command_path=command_path,
            command_sha256=digest(command_path),
        )
        report = pcb_thermal_via_coverage(
            authored,
            evidence=evidence,
            netlist_sha256=sha256(f"synthetic {case} netlist".encode()).hexdigest(),
            netlist=netlist,
            mode="review",
        )

        assert report.status == expected_status
        assert report.entries[0].connected_via_count == expected_vias
        check_native_layer_dimensions(
            authored,
            evidence,
            netlist,
            sha256(f"synthetic {case} netlist".encode()).hexdigest(),
            expected_status,
        )
        if case == "direct-plane":
            drill_nm = pad.connected_vias and next(
                via.drill_nm for via in snapshot.vias if via.id == pad.connected_vias[0]
            )
            assert drill_nm == 300_000
            for ratio, status in ((5000, "COMPLETE"), (4999, "INCOMPLETE")):
                aspect_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={
                                    "via_aspect_limit": ThermalViaAspectLimit(
                                        drill_depth_um=1500, maximum_ratio_milli=ratio
                                    ),
                                }
                            ),
                        )
                    }
                )
                aspect_report = pcb_thermal_via_coverage(
                    aspect_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert aspect_report.status == status
            quadrant_map = authored.model_copy(
                update={
                    "requirements": (
                        authored.requirements[0].model_copy(
                            update={"minimum_occupied_quadrants": 1}
                        ),
                    )
                }
            )
            quadrant_report = pcb_thermal_via_coverage(
                quadrant_map,
                evidence=evidence,
                netlist_sha256=report.netlist_sha256,
                netlist=netlist,
                mode="review",
            )
            assert quadrant_report.status == "INCOMPLETE"
            assert quadrant_report.entries[0].occupied_quadrants == ()
            for area, status in ((1, "COMPLETE"), (1_000_000_000, "INCOMPLETE")):
                area_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={
                                    "required_direct_plane_layers": ("F.Cu",),
                                    "minimum_direct_plane_area_um2": area,
                                }
                            ),
                        ),
                    }
                )
                area_report = pcb_thermal_via_coverage(
                    area_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert area_report.status == status
            peer_netlist = netlist.model_copy(
                update={
                    "components": {
                        **netlist.components,
                        "C1": ComponentContract(value="100nF", footprint="Synthetic:Cap_0603"),
                    },
                    "nets": {**netlist.nets, "GND": ("U1.2", "C1.2")},
                    "component_pin_numbers": {**netlist.component_pin_numbers, "C1": ("1", "2")},
                }
            )
            for peer, status in (("C1.2", "COMPLETE"), ("C2.2", "INCOMPLETE")):
                peer_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={
                                    "required_direct_plane_layers": ("F.Cu",),
                                    "shared_plane_pads": (peer,),
                                }
                            ),
                        ),
                    }
                )
                peer_report = pcb_thermal_via_coverage(
                    peer_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=peer_netlist,
                    mode="review",
                )
                assert peer_report.status == status
                common_map = peer_map.model_copy(
                    update={
                        "requirements": (
                            peer_map.requirements[0].model_copy(
                                update={"require_common_plane_island": True}
                            ),
                        ),
                    }
                )
                common_report = pcb_thermal_via_coverage(
                    common_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=peer_netlist,
                    mode="review",
                )
                assert common_report.status == status
            for layer, status in (("F.Cu", "COMPLETE"), ("B.Cu", "INCOMPLETE")):
                plane_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={"required_direct_plane_layers": (layer,)}
                            ),
                        ),
                    }
                )
                plane_report = pcb_thermal_via_coverage(
                    plane_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert plane_report.status == status
        if case == "control":
            for limit, status in ((1500, "COMPLETE"), (1499, "INCOMPLETE")):
                link_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={"maximum_via_link_um": limit}
                            ),
                        )
                    }
                )
                link_report = pcb_thermal_via_coverage(
                    link_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert link_report.status == status
            for minimum, status in ((1, "COMPLETE"), (2, "INCOMPLETE")):
                inner_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={"inner_via_radius_um": 500, "minimum_inner_vias": minimum}
                            ),
                        )
                    }
                )
                inner_report = pcb_thermal_via_coverage(
                    inner_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert inner_report.status == status
                assert inner_report.entries[0].inner_via_count == 1
            for limit, status in ((500, "COMPLETE"), (499, "INCOMPLETE")):
                nearest_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={"maximum_nearest_via_distance_um": limit}
                            ),
                        ),
                    }
                )
                nearest_report = pcb_thermal_via_coverage(
                    nearest_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert nearest_report.status == status
            for limit, status in ((1250, "COMPLETE"), (1249, "INCOMPLETE")):
                centroid_map = authored.model_copy(
                    update={
                        "requirements": (
                            authored.requirements[0].model_copy(
                                update={"maximum_via_centroid_offset_um": limit}
                            ),
                        ),
                    }
                )
                centroid_report = pcb_thermal_via_coverage(
                    centroid_map,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                )
                assert centroid_report.status == status
            spread_map = authored.model_copy(
                update={
                    "requirements": (
                        authored.requirements[0].model_copy(update={"minimum_via_spread_um2": 1}),
                    ),
                }
            )
            spread_report = pcb_thermal_via_coverage(
                spread_map,
                evidence=evidence,
                netlist_sha256=report.netlist_sha256,
                netlist=netlist,
                mode="review",
            )
            assert spread_report.status == "INCOMPLETE"
            assert spread_report.entries[0].via_spread_area_twice_nm2 == 0
            for field, limit in (
                ("minimum_via_diameter_um", 600),
                ("minimum_via_drill_um", 300),
                ("minimum_via_annular_ring_um", 150),
            ):
                for value, status in ((limit, "COMPLETE"), (limit + 1, "INCOMPLETE")):
                    dimension_map = authored.model_copy(
                        update={
                            "requirements": (
                                authored.requirements[0].model_copy(update={field: value}),
                            ),
                        }
                    )
                    dimension_report = pcb_thermal_via_coverage(
                        dimension_map,
                        evidence=evidence,
                        netlist_sha256=report.netlist_sha256,
                        netlist=netlist,
                        mode="review",
                    )
                    assert dimension_report.status == status
            annulus = authored.model_copy(
                update={
                    "requirements": (
                        authored.requirements[0].model_copy(update={"minimum_radius_um": 500}),
                    )
                }
            )
            assert (
                pcb_thermal_via_coverage(
                    annulus,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                ).status
                == "COMPLETE"
            )
            inner_fault = annulus.model_copy(
                update={
                    "requirements": (
                        annulus.requirements[0].model_copy(update={"minimum_radius_um": 501}),
                    )
                }
            )
            assert (
                pcb_thermal_via_coverage(
                    inner_fault,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                ).status
                == "INCOMPLETE"
            )
            scoped = authored.model_copy(
                update={
                    "requirements": (
                        authored.requirements[0].model_copy(
                            update={"minimum_via_spacing_um": 1000}
                        ),
                    )
                }
            )
            spaced = pcb_thermal_via_coverage(
                scoped,
                evidence=evidence,
                netlist_sha256=report.netlist_sha256,
                netlist=netlist,
                mode="review",
            )
            assert spaced.status == "COMPLETE"
            tighter = scoped.model_copy(
                update={
                    "requirements": (
                        scoped.requirements[0].model_copy(update={"minimum_via_spacing_um": 2001}),
                    )
                }
            )
            assert (
                pcb_thermal_via_coverage(
                    tighter,
                    evidence=evidence,
                    netlist_sha256=report.netlist_sha256,
                    netlist=netlist,
                    mode="review",
                ).status
                == "INCOMPLETE"
            )
