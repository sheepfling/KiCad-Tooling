"""Source-matched BOM navigation and CLI/MCP export parity."""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import cast

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.cross_probe import build_cross_probe
from kicad_tooling.hwrepo.cross_probe_admission import (
    admit_cross_probe_inputs,
    verify_cross_probe_inputs,
)
from kicad_tooling.hwrepo.cross_probe_board import (
    BoardFootprintAnchor,
    BoardFootprintAnchorsByCasefoldedReference,
    board_footprint_anchors,
)
from kicad_tooling.hwrepo.cross_probe_html import render_cross_probe
from kicad_tooling.hwrepo.cross_probe_models import CrossProbeReport
from kicad_tooling.hwrepo.cross_probe_operation_models import CrossProbeBuildRequest
from kicad_tooling.hwrepo.cross_probe_reconciliation import (
    CrossProbeLocationEvidence,
    build_cross_probe_entry,
)
from kicad_tooling.hwrepo.cross_probe_schematic import (
    schematic_drawing_bindings,
    schematic_symbol_anchors,
)
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.findings_view import build_findings_view
from kicad_tooling.hwrepo.findings_view_models import FindingsViewReport, ReviewDrawing
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import PurchasingComponent, PurchasingPlan, PurchasingReport
from kicad_tooling.hwrepo.purchasing_preference_models import PurchasingPreferences
from kicad_tooling.validate import hashes
from tests.cross_probe_board_support import source_bound_board_marker_resolution
from tests.cross_probe_schematic_support import cross_probe_fixture_tree
from tests.findings_view_support import add_native_review, select_schematic_geometry_toolchain
from tests.mcp_parity_support import (
    McpParityHarness,
    parity_native_evidence,
    parity_workspace,
    run_mcp_parity,
)
from tests.native_summary_support import replace_native_summary_catalog_digest

pytestmark = pytest.mark.template_checkout


def saved_inputs(root: Path, island: Path) -> tuple[Path, Path]:
    select_schematic_geometry_toolchain(island)
    native = parity_native_evidence(root, island)
    add_native_review(root, native)
    findings = build_findings_view(
        root, "controller", native, Path("build/findings-view/cross-probe")
    )
    config = load_config(root, "examples/projects/controller/project.json")
    source = hashes(root, config.source_roots)
    directory = root / "build/parts/cross-probe"
    directory.mkdir(parents=True)
    (directory / "netlist.xml").write_bytes((native.parent / "netlist.xml").read_bytes())
    plan = PurchasingPlan(
        status="NEEDS_PARTS",
        preferences=PurchasingPreferences(),
        components=(
            PurchasingComponent(
                reference="R1", value="1k", footprint="Pilot:R_Test", part_id="resistor-1k"
            ),
            PurchasingComponent(reference="R2", value="2k", footprint="Pilot:R_Test", dnp=True),
            PurchasingComponent(reference="U1", value="IC", footprint="Fixture:U"),
            PurchasingComponent(reference="C1", value="1u", footprint="Fixture:C"),
            PurchasingComponent(reference="C1", value="1u", footprint="Fixture:C"),
            PurchasingComponent(
                reference="J1", value="header", footprint="Fixture:J", exclude_from_bom=True
            ),
        ),
        lines=(),
        findings=(),
    )
    report = PurchasingReport(
        project_id="controller",
        status="NEEDS_PARTS",
        plan=plan,
        source_hashes=source,
        input_hashes={"examples/projects/controller/project.json": digest(island / "project.json")},
        netlist_sha256=digest(directory / "netlist.xml"),
        receipt_dir=str(directory),
    )
    path = directory / "report.json"
    write_model(path, report)
    return path, Path(findings.output_directory) / "review.json"


def test_matched_unplaced_excluded_and_duplicate_references(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    report = build_cross_probe(
        root, "controller", parts, findings, Path("build/cross-probe/review")
    )
    r1, r2, u1, c1a, c1b, j1 = report.entries
    assert r1.population == "FITTED"
    assert [(item.x_mm, item.y_mm, item.drawing_file) for item in r1.board] == [
        (100.0, 100.0, "pcb.svg")
    ]
    assert [(item.x_mm, item.y_mm, item.drawing_file) for item in r1.schematic] == [
        (76.2, 76.2, "schematic-1.svg")
    ]
    assert r2.population == "DNP" and not r2.board and not r2.schematic
    assert u1.population == "FITTED" and not u1.board and not u1.schematic
    assert c1a.population == c1b.population == "DUPLICATE"
    assert not c1a.board and not c1b.schematic
    assert j1.population == "EXCLUDED" and not j1.board
    assert report.variant_scope == "NOT_RECORDED"
    output = Path(report.output_directory)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert 'href="#marker-1-pcb-1"' in html
    assert 'id="marker-1-pcb-1" href="#component-1"' in html
    assert 'href="#marker-1-schematic-1"' in html
    assert "Variant identity is not recorded" in html
    assert read_model(output / "cross-probe.json", CrossProbeReport) == report
    assert all(digest(output / name) == sha for name, sha in report.artifacts_sha256.items())

    source_index = dict(report.source_hashes)
    variant_index = dict(report.variant_evidence_sha256)
    artifact_index = dict(report.artifacts_sha256)
    validated = CrossProbeReport.model_validate(
        {
            **report.model_dump(),
            "source_hashes": source_index,
            "variant_evidence_sha256": variant_index,
            "artifacts_sha256": artifact_index,
        }
    )
    source_index.clear()
    variant_index["variant/standard.csv"] = "a" * 64
    artifact_index.clear()
    assert validated.source_hashes == report.source_hashes
    assert "variant/standard.csv" not in validated.variant_evidence_sha256
    assert validated.artifacts_sha256 == report.artifacts_sha256
    assert not isinstance(validated.source_hashes, dict)
    assert not isinstance(validated.variant_evidence_sha256, dict)
    assert not isinstance(validated.artifacts_sha256, dict)
    serialized = validated.model_dump(mode="json")
    assert serialized["source_hashes"] == dict(validated.source_hashes)
    assert serialized["variant_evidence_sha256"] == dict(validated.variant_evidence_sha256)
    assert serialized["artifacts_sha256"] == dict(validated.artifacts_sha256)
    with pytest.raises(TypeError):
        validated.source_hashes["projects/controller/extra.kicad_sch"] = "b" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        validated.variant_evidence_sha256["variant/standard.csv"] = "c" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        validated.artifacts_sha256["other.html"] = "d" * 64  # type: ignore[index]


def test_stale_source_or_drawing_is_rejected(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    board = island / "kicad/controller.kicad_pcb"
    board.write_bytes(board.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="current project and source scope"):
        build_cross_probe(root, "controller", parts, findings)
    board.write_bytes(board.read_bytes()[:-1])
    (findings.parent / "pcb.svg").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="drawing changed"):
        build_cross_probe(root, "controller", parts, findings)


def test_stale_admitted_inputs_are_rejected_before_receipt_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    output = Path("build/cross-probe/preflight")

    def reject_stale_inputs(_root: Path, _admitted: object) -> None:
        raise ValueError("stale evidence at publication boundary")

    monkeypatch.setattr(
        "kicad_tooling.hwrepo.cross_probe.verify_cross_probe_inputs",
        reject_stale_inputs,
    )
    with pytest.raises(ValueError, match="publication boundary"):
        build_cross_probe(root, "controller", parts, findings, output)

    assert not (root / output).exists()


def test_rejects_native_summary_from_a_different_toolchain_catalog(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    replace_native_summary_catalog_digest(root, findings)

    with pytest.raises(ValueError, match="toolchain-catalog source differs"):
        build_cross_probe(root, "controller", parts, findings)


def test_revalidates_captured_toolchain_catalog_after_admission(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    request = CrossProbeBuildRequest(
        project_id="controller",
        parts_report=parts,
        findings_view=findings,
    )
    admitted = admit_cross_probe_inputs(root, request)
    catalog = root / admitted.project_configuration_sources.toolchains_catalog_source.path
    catalog.write_bytes(catalog.read_bytes() + b" ")

    with pytest.raises(ValueError, match="Cross-probe project configuration source changed"):
        verify_cross_probe_inputs(root, admitted)


def test_back_side_and_unsupported_frame_keep_coordinates_without_markers(
    tmp_path: Path,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board = island / "kicad/controller.kicad_pcb"
    source = board.read_text(encoding="utf-8")
    board.write_text(source.replace('(layer "F.Cu")', '(layer "B.Cu")', 1), encoding="utf-8")
    parts, findings = saved_inputs(root, island)
    saved = read_model(findings, FindingsViewReport)
    drawings = tuple(
        item.model_copy(update={"mapping_supported": False}) for item in saved.drawings
    )
    write_model(findings, saved.model_copy(update={"drawings": drawings}))
    report = build_cross_probe(root, "controller", parts, findings)
    r1 = report.entries[0]
    assert r1.board[0].side == "B.Cu" and r1.board[0].drawing_file is None
    assert r1.schematic[0].drawing_file is None
    assert "source coordinate" in " ".join(r1.issues)


def test_rejects_active_svg_even_if_a_saved_report_claims_its_hash(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    parts, findings = saved_inputs(root, island)
    drawing = findings.parent / "pcb.svg"
    drawing.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="150mm" '
        'viewBox="0 0 200 150"><script>alert(1)</script></svg>',
        encoding="utf-8",
    )
    saved = read_model(findings, FindingsViewReport)
    drawings = tuple(
        item.model_copy(update={"sha256": digest(drawing)}) if item.file == "pcb.svg" else item
        for item in saved.drawings
    )
    artifact_hashes = {**saved.artifacts_sha256, "pcb.svg": digest(drawing)}
    write_model(
        findings,
        saved.model_copy(update={"drawings": drawings, "artifacts_sha256": artifact_hashes}),
    )
    with pytest.raises(ValueError, match="active content"):
        build_cross_probe(root, "controller", parts, findings)


def test_board_parser_retains_duplicate_placements_without_a_unique_marker() -> None:
    source = (
        Path(__file__).parents[1]
        / "kicad_tooling/hwrepo/fixtures/pcb-decoupling-placement.kicad_pcb"
    )
    text = source.read_bytes()
    anchors = board_footprint_anchors(text)
    assert [(item.x_mm, item.y_mm) for item in anchors["c1"]] == [(11.0, 10.0)]
    duplicate = text.replace(b'(property "Reference" "C2")', b'(property "Reference" "c1")')
    duplicate_anchors = board_footprint_anchors(duplicate)
    assert [item.reference for item in duplicate_anchors["c1"]] == ["C1", "c1"]
    with pytest.raises(TypeError):
        cast(
            MutableMapping[str, tuple[BoardFootprintAnchor, ...]],
            anchors,
        )["c1"] = ()


def test_board_anchor_index_is_read_only_when_empty() -> None:
    anchors: BoardFootprintAnchorsByCasefoldedReference = board_footprint_anchors(b"(kicad_pcb)")
    assert not anchors
    with pytest.raises(TypeError):
        cast(
            MutableMapping[str, tuple[BoardFootprintAnchor, ...]],
            anchors,
        )["c1"] = ()


def test_hierarchy_and_multiunit_symbols_retain_exact_instances() -> None:
    root = "projects/demo/kicad/root.kicad_sch"
    child = "projects/demo/kicad/child.kicad_sch"
    resolution = schematic_symbol_anchors(
        cross_probe_fixture_tree(),
        root_path=root,
        project_directory="projects/demo/kicad",
        project_name="demo",
    )
    anchors = resolution.anchors_by_casefolded_reference
    assert resolution.status == "COMPLETE" and not resolution.issues
    assert set(resolution.source_hashes) == {root, child}
    assert [(item.x_mm, item.y_mm) for item in anchors["u1"]] == [(10.0, 20.0), (30.0, 20.0)]
    assert anchors["r1"][0].sheet_path == ("Power A",)
    assert anchors["r2"][0].sheet_path == ("Power B",)
    assert anchors["r1"][0].source_path == anchors["r2"][0].source_path == child
    assert anchors["r1"][0].sheet_instance_path != anchors["r2"][0].sheet_instance_path


def test_reused_child_symbols_link_only_to_their_exact_bound_drawings() -> None:
    root = "projects/demo/kicad/root.kicad_sch"
    child = "projects/demo/kicad/child.kicad_sch"
    resolution = schematic_symbol_anchors(
        cross_probe_fixture_tree(),
        root_path=root,
        project_directory="projects/demo/kicad",
        project_name="demo",
    )
    anchors = resolution.anchors_by_casefolded_reference
    assert resolution.status == "COMPLETE" and not resolution.issues
    child_sha256 = resolution.source_hashes[child]
    drawings = tuple(
        ReviewDrawing(
            kind="schematic",
            file=f"sheet-{index}.svg",
            source_artifact=f"schematic/demo-{name}.svg",
            sha256="a" * 64,
            width_mm=200,
            height_mm=150,
            mapping_supported=True,
            sheet_instance_path=anchors[reference][0].sheet_instance_path,
            sheet_path=anchors[reference][0].sheet_path,
            schematic_source=child,
            schematic_source_sha256=child_sha256,
        )
        for index, (reference, name) in enumerate((("r1", "PowerA"), ("r2", "PowerB")), 1)
    )
    binding_resolution = schematic_drawing_bindings(
        drawings, {child: child_sha256}, root_source=root, legacy_root_instance=None
    )
    assert binding_resolution.status == "COMPLETE" and not binding_resolution.issues
    bound = binding_resolution.drawings_by_instance
    assert len(bound) == 2
    locations = CrossProbeLocationEvidence(
        source_hashes=resolution.source_hashes,
        board_marker_resolution=source_bound_board_marker_resolution(
            board_path="projects/demo/kicad/demo.kicad_pcb",
            board_source_sha256=None,
        ),
        schematic_anchor_resolution=resolution,
        schematic_drawing_resolution=binding_resolution,
    )
    entries = tuple(
        build_cross_probe_entry(
            PurchasingComponent(reference=reference, value="1k", footprint="Res:R"),
            duplicate=False,
            origin="PARTS_PLAN",
            locations=locations,
        )
        for reference in ("R1", "R2")
    )
    assert entries[0].schematic[0].drawing_file == "sheet-1.svg"
    assert entries[1].schematic[0].drawing_file == "sheet-2.svg"
    report = CrossProbeReport(
        project_id="demo",
        parts_report="build/parts/report.json",
        parts_report_sha256="c" * 64,
        findings_view="build/findings/review.json",
        findings_view_sha256="d" * 64,
        source_hashes={child: child_sha256},
        entries=entries,
        drawings=drawings,
        output_directory="build/cross-probe",
    )
    html = render_cross_probe(report)
    first = html.split("sheet /Power A", 1)[1].split("</section>", 1)[0]
    second = html.split("sheet /Power B", 1)[1].split("</section>", 1)[0]
    assert 'id="marker-1-schematic-1"' in first
    assert 'id="marker-2-schematic-1"' not in first
    assert 'id="marker-2-schematic-1"' in second
    assert 'id="marker-1-schematic-1"' not in second

    stale = schematic_drawing_bindings(
        drawings, {child: "e" * 64}, root_source=root, legacy_root_instance=None
    )
    assert stale.status == "PARTIAL" and not stale.drawings_by_instance
    assert len(stale.issues) == 2
    duplicate = schematic_drawing_bindings(
        (drawings[0], drawings[0]),
        {child: child_sha256},
        root_source=root,
        legacy_root_instance=None,
    )
    assert duplicate.status == "PARTIAL" and not duplicate.drawings_by_instance
    assert "Multiple schematic drawings" in duplicate.issues[0]


class _CrossProbeParity(McpParityHarness):
    async def _case_test_cli_mcp_cross_probe_parity(self) -> None:
        parts, findings = saved_inputs(self.root, self.island)
        cli = await self.cli(
            "kicad_tooling.cross_probe",
            CrossProbeReport,
            "--project",
            "controller",
            "--parts-report",
            str(parts),
            "--findings-view",
            str(findings),
            "--output",
            "build/cross-probe/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "parts_report": parts.relative_to(self.root).as_posix(),
            "findings_view": findings.relative_to(self.root).as_posix(),
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue((await client.call_tool("export_bom_cross_probe", arguments)).is_error)
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(client, "export_bom_cross_probe", CrossProbeReport, arguments)
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_cross_probe_parity() -> None:
    run_mcp_parity(_CrossProbeParity, "_case_test_cli_mcp_cross_probe_parity")
