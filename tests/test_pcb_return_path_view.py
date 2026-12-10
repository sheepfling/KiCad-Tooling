"""Layer-aware visualization of authored PCB return copper."""

from __future__ import annotations

import hashlib
import shutil
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contract_coach import pinned_image
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbNetTieObservation,
    PcbPadConnectivityObservation,
    PcbTrackObservation,
    PcbViaObservation,
    PcbZoneFilledIslandObservation,
    PcbZoneIdentity,
    PcbZoneIslandIdentity,
    PcbZoneObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_connectivity_snapshot_io import write_pcb_connectivity_snapshot
from kicad_tooling.hwrepo.pcb_return_path_capture import native_probe_source
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_path_view import build_pcb_return_path_view
from kicad_tooling.hwrepo.pcb_return_path_view_models import PcbReturnPathViewReport
from tests.electrical_simulation_support import ISLAND, PROJECT, install_fixture
from tests.electrical_view_support import saved_electrical_view
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.support import reference_root

pytestmark = pytest.mark.template_checkout

_TRACK_ONE = "00000000-0000-0000-0000-000000000011"
_TRACK_TWO = "00000000-0000-0000-0000-000000000012"
_ZONE_ID = "00000000-0000-0000-0000-000000000021"


def _saved(
    root: Path,
    *,
    connected: bool = True,
    include_snapshot: bool = True,
    bonded: bool = False,
) -> Path:
    contract = install_fixture(root)
    domain = (
        PcbReturnDomainRequirement(
            id="serial-returns",
            basis="Two connector returns are joined by the exact fitted net tie.",
            topology="bonded",
            endpoints=(
                PcbReturnEndpointRequirement(
                    pad="J1.1", net="RETURN_A", footprint="Synthetic:TestPad"
                ),
                PcbReturnEndpointRequirement(
                    pad="J2.1", net="RETURN_B", footprint="Synthetic:TestPad"
                ),
            ),
            bonds=(
                PcbReturnBondRequirement(
                    reference="NT1",
                    footprint="Synthetic:NetTie",
                    pad_groups=(("NT1.1", "NT1.2"),),
                ),
            ),
        )
        if bonded
        else PcbReturnDomainRequirement(
            id="serial-returns",
            basis="Connector ground contacts are required to share a board return.",
            topology="direct",
            endpoints=(
                PcbReturnEndpointRequirement(
                    pad="J1.1", net="RETURN", footprint="Synthetic:TestPad"
                ),
                PcbReturnEndpointRequirement(
                    pad="J2.1", net="RETURN", footprint="Synthetic:TestPad"
                ),
            ),
        )
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic connector return review", domains=(domain,)
    )
    receipt = saved_electrical_view(
        root,
        contract.model_copy(update={"pcb_return_paths": requirement}),
        observed=None,
    )
    if not include_snapshot:
        return receipt

    config = selected_config(root, PROJECT)
    board = repo_path(root, config.project).with_suffix(".kicad_pcb")
    directory = receipt.parent / "pcb-connectivity"
    directory.mkdir()
    probe_path = directory / "native_pcb_probe.py"
    probe_path.write_text(native_probe_source(), encoding="utf-8")
    via_id = hashlib.sha256(b"synthetic return via").hexdigest()
    zone = PcbZoneIdentity(uuid=_ZONE_ID, layer="F.Cu")
    island = PcbZoneIslandIdentity(uuid=_ZONE_ID, layer="F.Cu", island_index=0)
    pads = (
        PcbPadConnectivityObservation(
            pad="J1.1",
            net="RETURN",
            footprint="Synthetic:TestPad",
            dnp=False,
            connected_pads=("J1.1", "J2.1") if connected else ("J1.1",),
            connected_zones=(zone,) if connected else (),
            connected_islands=(island,) if connected else (),
            connected_vias=(via_id,) if connected else (),
            positions_nm=((0, 0),),
        ),
        PcbPadConnectivityObservation(
            pad="J2.1",
            net="RETURN",
            footprint="Synthetic:TestPad",
            dnp=False,
            connected_pads=("J1.1", "J2.1") if connected else ("J2.1",),
            connected_zones=(zone,) if connected else (),
            connected_islands=(island,) if connected else (),
            connected_vias=(via_id,) if connected else (),
            positions_nm=((2_000_000, 0),),
        ),
    )
    vias = (
        (
            PcbViaObservation(
                id=via_id,
                net="RETURN",
                x_nm=1_000_000,
                y_nm=0,
                start_layer="F.Cu",
                end_layer="B.Cu",
                diameter_nm=500_000,
                drill_nm=250_000,
                kind="through",
                multiplicity=1,
            ),
        )
        if connected
        else ()
    )
    tracks = (
        (
            PcbTrackObservation(
                uuid=_TRACK_ONE,
                net="RETURN",
                layer="F.Cu",
                width_nm=200_000,
                start_nm=(0, 0),
                end_nm=(1_000_000, 0),
                geometry_kind="segment",
                start_pads=("J1.1",),
                start_vias=(),
                end_pads=(),
                end_vias=(via_id,),
                start_tracks=(),
                end_tracks=(),
            ),
            PcbTrackObservation(
                uuid=_TRACK_TWO,
                net="RETURN",
                layer="B.Cu",
                width_nm=250_000,
                start_nm=(1_000_000, 0),
                end_nm=(2_000_000, 0),
                geometry_kind="segment",
                start_pads=(),
                start_vias=(via_id,),
                end_vias=(),
                end_pads=("J2.1",),
                start_tracks=(),
                end_tracks=(),
            ),
        )
        if connected
        else ()
    )
    zones = (
        (
            PcbZoneObservation(
                uuid=_ZONE_ID,
                layer="F.Cu",
                name="RETURN_ZONE",
                net="RETURN",
                filled_island_count=1,
                unanchored_pad_island_indexes=(),
                filled_islands=(
                    PcbZoneFilledIslandObservation(
                        island_index=0,
                        outline_nm=(
                            (-500_000, -500_000),
                            (2_500_000, -500_000),
                            (2_500_000, 500_000),
                            (-500_000, 500_000),
                        ),
                    ),
                ),
            ),
        )
        if connected
        else ()
    )
    net_ties = ()
    if bonded:
        pads = (
            PcbPadConnectivityObservation(
                pad="J1.1",
                net="RETURN_A",
                footprint="Synthetic:TestPad",
                dnp=False,
                connected_pads=("J1.1", "NT1.1"),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
                positions_nm=((0, 0),),
            ),
            PcbPadConnectivityObservation(
                pad="NT1.1",
                net="RETURN_A",
                footprint="Synthetic:NetTie",
                dnp=False,
                connected_pads=("J1.1", "NT1.1"),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
                positions_nm=((1_000_000, 0),),
            ),
            PcbPadConnectivityObservation(
                pad="NT1.2",
                net="RETURN_B",
                footprint="Synthetic:NetTie",
                dnp=False,
                connected_pads=("J2.1", "NT1.2"),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
                positions_nm=((1_000_000, 1_000_000),),
            ),
            PcbPadConnectivityObservation(
                pad="J2.1",
                net="RETURN_B",
                footprint="Synthetic:TestPad",
                dnp=False,
                connected_pads=("J2.1", "NT1.2"),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
                positions_nm=((2_000_000, 0),),
            ),
        )
        vias = tracks = zones = ()
        net_ties = (
            PcbNetTieObservation(
                reference="NT1",
                footprint="Synthetic:NetTie",
                dnp=False,
                pad_groups=(("NT1.1", "NT1.2"),),
            ),
        )
    snapshot = PcbConnectivitySnapshot(
        schema_version="8",
        board_sha256=digest(board),
        kicad_version=config.kicad_version,
        image=pinned_image(config.image),
        probe_sha256=digest(probe_path),
        zones_refilled=True,
        pads=pads,
        net_ties=net_ties,
        zones=zones,
        vias=vias,
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=tracks,
        copper_layers=("F.Cu", "B.Cu"),
    )
    snapshot_path = directory / "snapshot.json"
    write_pcb_connectivity_snapshot(snapshot_path, snapshot)
    command = CommandEvidence(
        argv=(
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=64m",
            "-v",
            f"{root}:/work:ro",
            "-v",
            f"{directory}:/output:rw",
            "-w",
            "/work",
            "--entrypoint",
            "/usr/bin/python3",
            pinned_image(config.image),
            "-I",
            "-B",
            "/output/native_pcb_probe.py",
            "/work/" + Path(config.project).with_suffix(".kicad_pcb").as_posix(),
            "/output/snapshot.json",
        ),
        started_utc=datetime.now(UTC).isoformat(),
        returncode=0,
    )
    write_model(directory / "native.command.json", command)
    report = read_model(receipt, ElectricalAnalysisReport)
    artifacts = dict(report.artifacts_sha256)
    artifacts.update(
        {
            path.relative_to(receipt.parent).as_posix(): digest(path)
            for path in (probe_path, snapshot_path, directory / "native.command.json")
        }
    )
    write_model(
        receipt,
        report.model_copy(
            update={
                "artifacts_sha256": artifacts,
                "commands": {"pcb-connectivity": command},
            }
        ),
    )
    return receipt


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git", "build"))
    return root


def test_native_board_copper_components_show_layers_zones_tracks_and_vias(
    repository: Path,
) -> None:
    receipt = _saved(repository)
    report = build_pcb_return_path_view(repository, receipt, "serial-returns")

    assert report.status == "PASS"
    assert report.connectivity_status == "PASS"
    assert report.native_status == "CURRENT"
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    assert [item.status for item in report.endpoints] == ["MATCHED", "MATCHED"]
    assert len(report.components) == 1
    component = report.components[0]
    assert {item.layer for item in component.tracks} == {"F.Cu", "B.Cu"}
    assert len(component.vias) == 1
    assert component.vias[0].start_layer == "F.Cu"
    assert [(item.name, item.island_index) for item in component.zones] == [("RETURN_ZONE", 0)]
    saved = read_model(
        Path(report.output_directory) / "pcb-return-path-view.json", PcbReturnPathViewReport
    )
    assert saved == report
    assert isinstance(saved.artifacts_sha256, MappingProxyType)
    page = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "Native copper: <strong>CURRENT</strong>" in page
    assert "manufactured continuity" in page
    assert "F.Cu" in page and "B.Cu" in page


def test_open_return_and_stale_board_remain_distinct(repository: Path) -> None:
    receipt = _saved(repository, connected=False)
    open_view = build_pcb_return_path_view(repository, receipt, "serial-returns")
    assert open_view.status == "FAIL"
    assert open_view.connectivity_status == "FAIL"
    assert open_view.native_status == "CURRENT"
    assert len(open_view.components) == 2
    board = repository / ISLAND / "kicad/controller.kicad_pcb"
    board.write_bytes(board.read_bytes() + b"\n")
    stale_view = build_pcb_return_path_view(repository, receipt, "serial-returns")
    assert stale_view.status == "STALE"
    assert stale_view.connectivity_status == "FAIL"
    assert stale_view.native_status == "STALE"


def test_missing_native_snapshot_stays_unreviewed(repository: Path) -> None:
    receipt = _saved(repository, include_snapshot=False)
    report = build_pcb_return_path_view(repository, receipt, "serial-returns")
    assert report.status == "UNREVIEWED"
    assert report.connectivity_status == "UNREVIEWED"
    assert report.native_status == "UNREVIEWED"
    assert all(item.status == "UNREVIEWED" for item in report.endpoints)
    assert not report.components


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="The PCB return requirements still need review."),
        AnalysisNotApplicable(mode="not_applicable", reason="This project has no PCB returns."),
    ),
)
def test_pending_or_not_applicable_return_requirements_cannot_create_a_view(
    repository: Path, state: AnalysisPending | AnalysisNotApplicable
) -> None:
    contract = install_fixture(repository).model_copy(update={"pcb_return_paths": state})
    receipt = saved_electrical_view(repository, contract, observed=None)

    with pytest.raises(TypeError, match="no authored PCB return-path requirements"):
        build_pcb_return_path_view(repository, receipt, "serial-returns")


def test_authored_net_tie_is_shown_between_separate_native_copper_groups(
    repository: Path,
) -> None:
    receipt = _saved(repository, bonded=True)
    report = build_pcb_return_path_view(repository, receipt, "serial-returns")

    assert report.status == "PASS"
    assert report.connectivity_status == "PASS"
    assert report.topology == "bonded"
    assert len(report.components) == 2
    assert [(item.reference, item.status) for item in report.bonds] == [("NT1", "PASS")]
    page = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "Authored net-tie bridges" in page
    assert "NT1.1, NT1.2" in page


class _PcbReturnPathParity(McpParityHarness):
    async def _case_test_cli_mcp_pcb_return_path_view_parity(self) -> None:
        receipt = _saved(self.root).relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.pcb_return_path_view",
            PcbReturnPathViewReport,
            "--receipt",
            receipt,
            "--domain-id",
            "serial-returns",
            "--output",
            "build/pcb-return-path-view/cli",
        )
        arguments = {
            "receipt": receipt,
            "domain_id": "serial-returns",
            "view_id": "mcp",
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_pcb_return_path_view", PcbReturnPathViewReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_pcb_return_path_view_parity() -> None:
    run_mcp_parity(
        _PcbReturnPathParity,
        "_case_test_cli_mcp_pcb_return_path_view_parity",
    )
