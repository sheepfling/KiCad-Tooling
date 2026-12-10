"""Authored box clearance from verified board mesh and assembly placement."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo import assembly_clearance as assembly_clearance_module
from kicad_tooling.hwrepo.assembly_clearance import build_assembly_clearance
from kicad_tooling.hwrepo.assembly_clearance_models import (
    AssemblyClearanceReport,
    AssemblyFreeSpaceBox,
)
from kicad_tooling.hwrepo.assembly_review_models import (
    AssemblyPlacement,
    AssemblyPlacementContract,
    AssemblyReviewReport,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from tests.assembly_solid_fixture import write_box_glb
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.test_assembly_review import inputs

pytestmark = pytest.mark.template_checkout

from tests.assembly_clearance_test_support import BOARD, _box, _contract


def test_mesh_surface_intersection_overrides_clear_box(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    original = read_model(placement, AssemblyPlacementContract)
    crossing = AssemblyPlacement(
        source_frame="enclosure-local",
        target_frame="board-export",
        translation_mm=(0, 0, 0),
        rotation_xyzw=(0, 0, 2**-0.5, 2**-0.5),
    )
    write_model(placement, original.model_copy(update={"placement": crossing}))
    clearance = _contract(
        root,
        island,
        placement,
        AssemblyFreeSpaceBox(
            lower=(-0.002, -0.002, -0.001),
            upper=(0.002, 0.002, 0.001),
            basis="Synthetic crossing surfaces inside a broad box",
        ),
    )
    report = build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert report.status == "MESH_SURFACE_INTERSECTION"
    assert report.surface_status == "INTERSECTING"
    assert report.surface_gap_mm == 0
    assert report.minimum_margin_mm is not None and report.minimum_margin_mm > 0


def test_low_mesh_surface_gap_overrides_clear_box(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    original = read_model(placement, AssemblyPlacementContract)
    near = AssemblyPlacement(
        source_frame="enclosure-local",
        target_frame="board-export",
        translation_mm=(0, 0.05, 0),
        rotation_xyzw=(0, 0, 0, 1),
    )
    write_model(placement, original.model_copy(update={"placement": near}))
    clearance = _contract(
        root,
        island,
        placement,
        AssemblyFreeSpaceBox(
            lower=(-0.002, -0.002, -0.001),
            upper=(0.002, 0.002, 0.001),
            basis="Synthetic separated surfaces inside a broad box",
        ),
    )
    report = build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert report.status == "LOW_SURFACE_GAP"
    assert report.surface_status == "SEPARATED"
    assert report.surface_gap_mm == pytest.approx(0.05)


@pytest.mark.parametrize(
    ("lower", "upper", "expected_solid", "expected_status"),
    (
        ((-2, -2, -1), (2, 2, 1), "BOARD_INSIDE_SOLID", "ENCLOSURE_SOLID_INTERFERENCE"),
        ((3, 3, 3), (5, 5, 5), "BOARD_OUTSIDE_SOLID", "CLEAR_WITHIN_BOX"),
    ),
)
def test_clearance_reports_closed_solid_interference_and_outside_controls(
    tmp_path: Path,
    lower: tuple[float, float, float],
    upper: tuple[float, float, float],
    expected_solid: str,
    expected_status: str,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement_path = inputs(root, island)
    enclosure = island / "cad/enclosure.glb"
    write_box_glb(enclosure, lower, upper)
    placement = read_model(placement_path, AssemblyPlacementContract)
    identity = AssemblyPlacement(
        source_frame=placement.enclosure_frame,
        target_frame=placement.board_frame,
        translation_mm=(0, 0, 0),
        rotation_xyzw=(0, 0, 0, 1),
    )
    write_model(
        placement_path,
        placement.model_copy(
            update={
                "enclosure_sha256": digest(enclosure),
                "enclosure_unit": "mm",
                "placement": identity,
            }
        ),
    )
    clearance = _contract(
        root,
        island,
        placement_path,
        AssemblyFreeSpaceBox(
            lower=(-1.5, -0.5, -1),
            upper=(1.5, 0.5, 1),
            basis="Synthetic board envelope used only for solid-containment controls",
        ),
    )

    report = build_assembly_clearance(root, "controller", board_receipt, placement_path, clearance)

    assert report.solid_containment_status == expected_solid
    assert report.status == expected_status
    assert report.solid_enclosure_components == 1
    assert report.solid_board_components == 1
    assert not report.fit_certified and not report.enclosure_mesh_clearance_assessed
    html = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "Board relation to closed enclosure material" in html


@pytest.mark.parametrize(
    ("box", "expected"), ((_box(), "CLEAR_WITHIN_BOX"), (_box(x_max=-0.012), "BOX_INTERFERENCE"))
)
def test_review_binds_models_contract_and_face_margins(
    tmp_path: Path, box: AssemblyFreeSpaceBox, expected: str
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, box)
    report = build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert report.status == expected
    assert report.referenced_vertices == 4
    assert not report.fit_certified and not report.enclosure_mesh_clearance_assessed
    assert report.surface_status == "SEPARATED" and report.surface_gap_mm is not None
    directory = Path(report.output_directory)
    assert read_model(directory / "assembly-clearance.json", AssemblyClearanceReport) == report
    assert (directory / "assembly/board.glb").read_bytes() == BOARD.read_bytes()
    html = (directory / "index.html").read_text(encoding="utf-8")
    assert 'src="assembly/index.html"' in html
    assert "Mesh surface gap and intersections" in html
    assert report.clearance_contract_sha256 == digest(clearance)
    assert not isinstance(report.source_hashes, dict)
    assert not isinstance(report.artifacts_sha256, dict)
    with pytest.raises(TypeError):
        report.artifacts_sha256["other.html"] = "c" * 64  # type: ignore[index]

    source_index = dict(report.source_hashes)
    artifact_index = dict(report.artifacts_sha256)
    validated = AssemblyClearanceReport.model_validate(
        {
            **report.model_dump(),
            "source_hashes": source_index,
            "artifacts_sha256": artifact_index,
        }
    )
    source_index.clear()
    artifact_index.clear()
    assert validated.source_hashes == report.source_hashes
    assert validated.artifacts_sha256 == report.artifacts_sha256
    assert not isinstance(validated.source_hashes, dict)
    assert not isinstance(validated.artifacts_sha256, dict)
    serialized = validated.model_dump(mode="json")
    assert serialized["source_hashes"] == dict(validated.source_hashes)
    assert serialized["artifacts_sha256"] == dict(validated.artifacts_sha256)
    with pytest.raises(TypeError):
        validated.source_hashes["projects/controller/extra.kicad_sch"] = "a" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        validated.artifacts_sha256["other.html"] = "b" * 64  # type: ignore[index]


def test_missing_placement_keeps_box_unassessed(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island, placement=False)
    clearance = _contract(root, island, placement, _box())
    report = build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert report.status == "UNASSESSED"
    assert report.minimum_margin_mm is None and not report.face_margins_mm
    assert report.surface_status == "UNASSESSED"
    assert any("complete placed assembly" in item for item in report.issues)


def test_changed_enclosure_keeps_box_unassessed(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, _box())
    enclosure = island / "cad/enclosure.glb"
    enclosure.write_bytes(enclosure.read_bytes() + b"changed")
    report = build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert report.status == "UNASSESSED"
    assert report.minimum_margin_mm is None
    assert report.surface_status == "UNASSESSED"
    assert any("Enclosure GLB differs" in item for item in report.issues)


def test_changed_placement_contract_is_rejected(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, _box())
    placement.write_bytes(placement.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="does not bind"):
        build_assembly_clearance(root, "controller", board_receipt, placement, clearance)


def test_toolchain_catalog_change_after_capture_blocks_clearance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, _box())
    capture = assembly_clearance_module.capture_project_configuration_by_id

    def capture_then_change_catalog(root: Path, project_id: str) -> ProjectConfigurationSources:
        sources = capture(root, project_id)
        catalog = root / sources.toolchains_catalog_source.path
        catalog.write_bytes(catalog.read_bytes() + b" ")
        return sources

    monkeypatch.setattr(
        assembly_clearance_module,
        "capture_project_configuration_by_id",
        capture_then_change_catalog,
    )
    with pytest.raises(ValueError, match="Assembly clearance configuration source changed"):
        build_assembly_clearance(root, "controller", board_receipt, placement, clearance)


def test_clearance_passes_one_configuration_capture_into_nested_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, _box())
    build_review = assembly_clearance_module.build_assembly_review
    captured: list[ProjectConfigurationSources] = []
    capture = assembly_clearance_module.capture_project_configuration_by_id

    def record_capture(root: Path, project_id: str) -> ProjectConfigurationSources:
        sources = capture(root, project_id)
        captured.append(sources)
        return sources

    def mutate_catalog_before_nested_review(
        root: Path,
        project_id: str,
        board_receipt: Path,
        placement_contract: Path,
        output: Path | None = None,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ) -> AssemblyReviewReport:
        assert project_configuration_sources is captured[0]
        sources = project_configuration_sources
        assert sources is not None
        catalog = root / sources.toolchains_catalog_source.path
        catalog.write_bytes(catalog.read_bytes() + b" ")
        return build_review(
            root,
            project_id,
            board_receipt,
            placement_contract,
            output,
            project_configuration_sources=project_configuration_sources,
        )

    monkeypatch.setattr(
        assembly_clearance_module,
        "capture_project_configuration_by_id",
        record_capture,
    )
    monkeypatch.setattr(
        assembly_clearance_module,
        "build_assembly_review",
        mutate_catalog_before_nested_review,
    )
    with pytest.raises(ValueError, match="Assembly review configuration source changed"):
        build_assembly_clearance(root, "controller", board_receipt, placement, clearance)
    assert len(captured) == 1


class _ClearanceParity(McpParityHarness):
    async def _case_clearance(self) -> None:
        board, placement = inputs(self.root, self.island)
        clearance = _contract(self.root, self.island, placement, _box())
        cli = await self.cli(
            "kicad_tooling.assembly_clearance",
            AssemblyClearanceReport,
            "--project",
            "controller",
            "--board-receipt",
            str(board),
            "--placement-contract",
            str(placement),
            "--clearance-contract",
            str(clearance),
            "--output",
            "build/assembly-clearance/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "board_receipt": board.relative_to(self.root).as_posix(),
            "placement_contract": placement.relative_to(self.root).as_posix(),
            "clearance_contract": clearance.relative_to(self.root).as_posix(),
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_assembly_clearance", AssemblyClearanceReport, arguments
            )
        self.assertNotEqual(cli.output_directory, mcp.output_directory)
        self.assertEqual(cli.status, mcp.status)
        self.assertEqual(cli.face_margins_mm, mcp.face_margins_mm)
        self.assertEqual(cli.minimum_margin_mm, mcp.minimum_margin_mm)
        cli_viewer = Path(cli.output_directory) / "assembly/index.html"
        mcp_viewer = Path(mcp.output_directory) / "assembly/index.html"
        self.assertEqual(cli_viewer.read_bytes(), mcp_viewer.read_bytes())
        for key in (
            "output_directory",
            "assembly_review",
            "assembly_review_sha256",
            "artifacts_sha256",
        ):
            cli = cli.model_copy(update={key: getattr(mcp, key)})
        self.assertEqual(cli, mcp)


@pytest.mark.parity_lint
def test_cli_mcp_assembly_clearance_parity() -> None:
    run_mcp_parity(_ClearanceParity, "_case_clearance")
