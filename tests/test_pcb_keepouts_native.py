"""Exact-version native extraction of synthetic PCB keepout rule areas."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ComponentIdentity,
    IgnoredChecks,
    NetlistContract,
    PcbRfAntennaKeepout,
    PcbRfAntennaPolygon,
    PcbRfModuleAntennaMap,
    PcbRfModuleAntennaRequirement,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
)
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbRuleAreaObservation,
    PcbRuleAreaPolygonObservation,
)
from kicad_tooling.hwrepo.pcb_keepout_models import PcbKeepoutMap, PcbKeepoutRequirement
from kicad_tooling.hwrepo.pcb_keepouts import pcb_keepout_entries, pcb_rule_area_geometry_sha256
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
)
from kicad_tooling.hwrepo.pcb_rf_antenna import pcb_rf_module_antenna_entries

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.native_kicad,
    pytest.mark.pcb_lint,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

FIXTURE = Path(__file__).parent / "fixtures/design_lint/pcb-keepout-rule-area.kicad_pcb"


@pytest.mark.parametrize(
    ("expected_version", "image"),
    (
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
    ),
)
def test_native_schema_15_snapshot_records_keepout_footprint_and_empty_touch_evidence(
    tmp_path: Path, expected_version: str, image: str
) -> None:
    root = tmp_path / "project"
    board_relative = "projects/synthetic/kicad/board.kicad_pcb"
    board = root / board_relative
    board.parent.mkdir(parents=True)
    board.write_bytes(FIXTURE.read_bytes())
    project_path = root / "projects/synthetic/kicad/board.kicad_pro"
    project_path.write_text("{}\n", encoding="utf-8")
    config = ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic-keepout",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id=f"kicad-{expected_version}",
        kicad_version=expected_version,
        image=image,
        project="projects/synthetic/kicad/board.kicad_pro",
        source_roots=("projects/synthetic",),
        required_inputs=(board_relative,),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )

    command, snapshot = capture_native_pcb_connectivity(
        root, config, root / "build/tests/native-keepout" / expected_version
    )

    assert command.returncode == 0, command.stderr or command.error
    assert snapshot is not None
    assert snapshot.kicad_version == expected_version
    assert snapshot.schema_version == "18"
    assert snapshot.touch_pad_clearance_observations == ()
    assert snapshot.touch_pad_clearance_requests_sha256 is None
    assert snapshot.board_sha256
    assert snapshot.probe_sha256 == expected_probe_sha256()
    assert len(snapshot.rule_areas) == 3
    footprints = {item.reference: item for item in snapshot.footprints}
    assert tuple(item.reference for item in snapshot.footprints) == ("U1", "U2", "U3")
    assert set(footprints) == {"U1", "U2", "U3"}
    assert footprints["U1"].footprint == "RF_Module:Probe_Module"
    assert footprints["U1"].dnp is False
    assert footprints["U1"].position_nm == (20_000_000, 20_000_000)
    assert footprints["U1"].orientation_microdegrees == 90_000_000
    assert footprints["U1"].side == "F.Cu"
    assert footprints["U2"].footprint == "RF_Module:Probe_Module"
    assert footprints["U2"].dnp is False
    assert footprints["U2"].position_nm == (30_000_000, 25_000_000)
    assert footprints["U2"].orientation_microdegrees == 270_000_000
    assert footprints["U2"].side == "B.Cu"
    assert footprints["U3"].footprint == "RF_Module:Probe_Module"
    assert footprints["U3"].dnp is False
    assert footprints["U3"].position_nm == (40_000_000, 40_000_000)
    assert footprints["U3"].orientation_microdegrees == 30_000_000
    assert footprints["U3"].side == "F.Cu"
    assert {item.pad for item in snapshot.pads} == {"U1.1", "U2.1", "U3.1"}
    pads = {item.pad: item for item in snapshot.pads}
    assert pads["U1.1"].positions_nm == ((20_000_000, 19_000_000),)
    assert pads["U2.1"].positions_nm == ((30_000_000, 24_000_000),)
    assert pads["U3.1"].positions_nm == ((40_866_025, 39_500_000),)
    assert all(
        item.footprint == footprints[item.pad.split(".")[0]].footprint for item in snapshot.pads
    )
    assert all(item.dnp == footprints[item.pad.split(".")[0]].dnp for item in snapshot.pads)
    areas: dict[str, PcbRuleAreaObservation] = {item.name: item for item in snapshot.rule_areas}
    front_area = areas["SYNTHETIC_ANTENNA_KEEPOUT"]
    assert front_area.layers == ("F.Cu", "B.Cu")
    assert front_area.net is None
    assert len(front_area.polygons) == 1
    assert set(front_area.polygons[0].outline_nm) == {
        (10_000_000, 10_000_000),
        (10_000_000, 12_000_000),
        (13_000_000, 12_000_000),
        (13_000_000, 10_000_000),
    }
    angled_area = areas["SYNTHETIC_ANTENNA_KEEPOUT_ANGLED"]
    assert set(angled_area.polygons[0].outline_nm) == {
        (40_000_000, 40_000_000),
        (42_598_076, 38_500_000),
        (43_098_076, 39_366_025),
        (40_500_000, 40_866_025),
    }
    for keepout in areas.values():
        assert keepout.net is None
        assert keepout.forbids_tracks
        assert keepout.forbids_vias
        assert keepout.forbids_pads
        assert keepout.forbids_zone_fills
        assert not keepout.forbids_footprints

    module_identity = {
        "expected_symbol": "RF_Module:Probe_Module",
        "expected_footprint": "RF_Module:Probe_Module",
        "expected_part_id": "RF-PROBE",
        "rf_feed_net": "RF_FEED",
    }
    requirements = PcbRfModuleAntennaMap(
        basis="Synthetic native placement-relative RF keepout fixture",
        requirements=(
            PcbRfModuleAntennaRequirement(
                id="front-module",
                basis="Synthetic front-side module-local polygon",
                reference="U1",
                rf_feed_pad="U1.1",
                keepout=PcbRfAntennaKeepout(
                    name="SYNTHETIC_ANTENNA_KEEPOUT",
                    local_polygons=(
                        PcbRfAntennaPolygon(
                            outline_nm=(
                                (10_000_000, -10_000_000),
                                (8_000_000, -10_000_000),
                                (8_000_000, -7_000_000),
                                (10_000_000, -7_000_000),
                            )
                        ),
                    ),
                    layers=("F.Cu", "B.Cu"),
                    forbids_tracks=True,
                    forbids_vias=True,
                    forbids_pads=True,
                    forbids_zone_fills=True,
                    forbids_footprints=False,
                ),
                **module_identity,
                disposition="onboard_antenna",
            ),
            PcbRfModuleAntennaRequirement(
                id="back-module",
                basis="Synthetic back-side module-local polygon",
                reference="U2",
                rf_feed_pad="U2.1",
                keepout=PcbRfAntennaKeepout(
                    name="SYNTHETIC_ANTENNA_KEEPOUT_BACK",
                    local_polygons=(
                        PcbRfAntennaPolygon(
                            outline_nm=(
                                (0, 0),
                                (3_000_000, 0),
                                (3_000_000, 2_000_000),
                                (0, 2_000_000),
                            )
                        ),
                    ),
                    layers=("F.Cu", "B.Cu"),
                    forbids_tracks=True,
                    forbids_vias=True,
                    forbids_pads=True,
                    forbids_zone_fills=True,
                    forbids_footprints=False,
                ),
                **module_identity,
                disposition="onboard_antenna",
            ),
            PcbRfModuleAntennaRequirement(
                id="angled-module",
                basis="Synthetic 30-degree module-local polygon",
                reference="U3",
                rf_feed_pad="U3.1",
                keepout=PcbRfAntennaKeepout(
                    name="SYNTHETIC_ANTENNA_KEEPOUT_ANGLED",
                    local_polygons=(
                        PcbRfAntennaPolygon(
                            outline_nm=(
                                (0, 0),
                                (3_000_000, 0),
                                (3_000_000, 1_000_000),
                                (0, 1_000_000),
                            )
                        ),
                    ),
                    layers=("F.Cu", "B.Cu"),
                    forbids_tracks=True,
                    forbids_vias=True,
                    forbids_pads=True,
                    forbids_zone_fills=True,
                    forbids_footprints=False,
                ),
                **module_identity,
                disposition="onboard_antenna",
            ),
        ),
    )
    netlist = NetlistContract(
        components={
            "U1": ComponentContract(
                value="Probe_Module",
                footprint="RF_Module:Probe_Module",
                part_id="RF-PROBE",
            ),
            "U2": ComponentContract(
                value="Probe_Module",
                footprint="RF_Module:Probe_Module",
                part_id="RF-PROBE",
            ),
            "U3": ComponentContract(
                value="Probe_Module",
                footprint="RF_Module:Probe_Module",
                part_id="RF-PROBE",
            ),
        },
        nets={"RF_FEED": ("U1.1", "U2.1", "U3.1")},
        component_symbols={
            "U1": "RF_Module:Probe_Module",
            "U2": "RF_Module:Probe_Module",
            "U3": "RF_Module:Probe_Module",
        },
    )
    rf_entries = pcb_rf_module_antenna_entries(requirements, netlist, snapshot)
    assert tuple(item.id for item in rf_entries) == (
        "angled-module",
        "back-module",
        "front-module",
    )
    assert all(item.status == "COMPLETE" for item in rf_entries)
    assert {item.id: item.observed_keepout_uuids for item in rf_entries} == {
        "angled-module": ("32345678-1234-5678-1234-567812345678",),
        "back-module": ("22345678-1234-5678-1234-567812345678",),
        "front-module": ("12345678-1234-5678-1234-567812345678",),
    }
    front_requirement = next(
        item for item in requirements.requirements if item.id == "front-module"
    )
    assert front_requirement.keepout is not None
    first_polygon = front_requirement.keepout.local_polygons[0]
    shifted_polygon = first_polygon.model_copy(
        update={
            "outline_nm": tuple((x + 100_000, y) for x, y in first_polygon.outline_nm),
        }
    )
    shifted_keepout = front_requirement.keepout.model_copy(
        update={
            "local_polygons": (shifted_polygon, *front_requirement.keepout.local_polygons[1:]),
        }
    )
    shifted_requirement = front_requirement.model_copy(update={"keepout": shifted_keepout})
    shifted_map = requirements.model_copy(
        update={
            "requirements": tuple(
                shifted_requirement if item.id == front_requirement.id else item
                for item in requirements.requirements
            ),
        }
    )
    shifted_entries = pcb_rf_module_antenna_entries(shifted_map, netlist, snapshot)
    shifted_front = next(item for item in shifted_entries if item.id == "front-module")
    assert shifted_front.status == "INCOMPLETE"
    assert any("geometry does not match" in issue for issue in shifted_front.issues)

    # This expectation is authored from the checked-in synthetic board coordinates,
    # not derived from the native snapshot being verified.
    expected_keepout = PcbRuleAreaObservation(
        uuid="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        name="SYNTHETIC_ANTENNA_KEEPOUT",
        layers=("F.Cu", "B.Cu"),
        net=None,
        polygons=(
            PcbRuleAreaPolygonObservation(
                outline_nm=(
                    (10_000_000, 10_000_000),
                    (10_000_000, 12_000_000),
                    (13_000_000, 12_000_000),
                    (13_000_000, 10_000_000),
                )
            ),
        ),
        forbids_tracks=True,
        forbids_vias=True,
        forbids_pads=True,
        forbids_zone_fills=True,
        forbids_footprints=False,
    )
    requirement = PcbKeepoutRequirement(
        id="front-antenna-window",
        basis="Synthetic board-coordinate keepout requirement",
        name=expected_keepout.name,
        geometry_sha256=pcb_rule_area_geometry_sha256(expected_keepout),
        layers=expected_keepout.layers,
        forbids_tracks=expected_keepout.forbids_tracks,
        forbids_vias=expected_keepout.forbids_vias,
        forbids_pads=expected_keepout.forbids_pads,
        forbids_zone_fills=expected_keepout.forbids_zone_fills,
        forbids_footprints=expected_keepout.forbids_footprints,
    )
    keepout_map = PcbKeepoutMap(
        basis="Synthetic independently authored native-rule-area expectation",
        requirements=(requirement,),
    )
    (native_control,) = pcb_keepout_entries(keepout_map, snapshot)
    assert native_control.status == "COMPLETE"
    assert native_control.observed_geometry_sha256 == native_control.expected_geometry_sha256

    shifted_outline = tuple((x, y + 1_000_000) for x, y in expected_keepout.polygons[0].outline_nm)
    shifted_expected = expected_keepout.model_copy(
        update={
            "polygons": (PcbRuleAreaPolygonObservation(outline_nm=shifted_outline),),
        }
    )
    incorrect_requirement = requirement.model_copy(
        update={"geometry_sha256": pcb_rule_area_geometry_sha256(shifted_expected)}
    )
    wrong_map = keepout_map.model_copy(update={"requirements": (incorrect_requirement,)})
    (native_fault,) = pcb_keepout_entries(wrong_map, snapshot)
    assert native_fault.status == "INCOMPLETE"
    assert any("geometry differs" in issue for issue in native_fault.issues)
