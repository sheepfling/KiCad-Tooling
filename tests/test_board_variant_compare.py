"""Comparison of two saved native board populations and CLI/MCP parity."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType

import pytest
from mcp import Client

from kicad_tooling.hwrepo import board_variant_compare
from kicad_tooling.hwrepo.board_variant_compare import compare_board_variants
from kicad_tooling.hwrepo.board_variant_compare_models import BoardVariantComparisonReport
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.native_summary_support import replace_native_summary_catalog_digest
from tests.test_cross_probe_variant import build_named_variant_inputs

pytestmark = pytest.mark.template_checkout


def test_named_board_variants_compare_references_and_fitted_quantities(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island)
    report = compare_board_variants(
        root,
        "controller",
        findings,
        "STANDARD",
        "ALT",
        Path("build/board-variant-comparison/review"),
    )
    assert report.before.name == "STANDARD" and report.after.name == "ALT"
    rows = {item.reference: item for item in report.references}
    assert rows["R1"].change == "CHANGED"
    assert rows["R1"].before and rows["R1"].after
    assert rows["R1"].before.board == "FITTED" and rows["R1"].after.board == "DNP"
    assert rows["R2"].before and rows["R2"].after
    assert rows["R2"].before.schematic == "DNP"
    assert rows["R2"].after.part_id == "resistor-alt"
    assert rows["J9"].change == "UNCHANGED"
    assert report.before.unresolved_fitted == report.after.unresolved_fitted == ("J9",)
    assert report.schema_version == "2"
    assert report.quantity_scope == "IDENTIFIED_REFERENCES_ONLY"
    assert {(item.part_id, item.change, item.before, item.after) for item in report.quantities} == {
        ("resistor-1k", "REMOVED", 1, 0),
        ("resistor-alt", "ADDED", 0, 1),
    }
    output = Path(report.output_directory)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "STANDARD → ALT" in html
    assert "Unresolved fitted references" in html
    assert "Grouped fitted quantities (identified references only)" in html
    assert read_model(output / "comparison.json", BoardVariantComparisonReport) == report
    assert digest(output / "index.html") == report.artifacts_sha256["index.html"]
    assert isinstance(report.source_hashes, MappingProxyType)
    assert isinstance(report.before.evidence_sha256, MappingProxyType)


def test_complete_population_marks_quantities_as_all_fitted_references(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island, include_unresolved_fitted=False)
    report = compare_board_variants(
        root,
        "controller",
        findings,
        "STANDARD",
        "ALT",
        Path("build/board-variant-comparison/complete-quantity-scope"),
    )

    assert report.before.unresolved_fitted == report.after.unresolved_fitted == ()
    assert report.quantity_scope == "ALL_FITTED_REFERENCES"


def test_partial_native_capture_is_rejected_without_a_comparison(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island, incomplete_capture=True)
    output = Path("build/board-variant-comparison/incomplete-native-capture")

    with pytest.raises(ValueError, match="population is not complete for this PCB source"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT", output)

    assert not (root / output).exists()


def test_schema_1_quantity_scope_compatibility_and_schema_2_consistency(
    tmp_path: Path,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island)
    report = compare_board_variants(root, "controller", findings, "STANDARD", "ALT")
    legacy = report.model_dump(mode="json")
    legacy["schema_version"] = "1"
    legacy.pop("quantity_scope")

    restored = BoardVariantComparisonReport.model_validate_json(json.dumps(legacy))
    assert restored.schema_version == "1"
    assert restored.quantity_scope is None

    inconsistent = report.model_dump(mode="json")
    inconsistent["quantity_scope"] = "ALL_FITTED_REFERENCES"
    with pytest.raises(ValueError, match="quantity scope differs from unresolved references"):
        BoardVariantComparisonReport.model_validate_json(json.dumps(inconsistent))

    unresolved_counted = report.model_dump(mode="json")
    grouped = next(row for row in unresolved_counted["quantities"] if row["before_references"])
    grouped["before_references"].append("J9")
    grouped["before"] = len(grouped["before_references"])
    with pytest.raises(ValueError, match="Unresolved fitted references cannot appear"):
        BoardVariantComparisonReport.model_validate_json(json.dumps(unresolved_counted))


def test_changed_native_variant_or_ambiguous_selection_is_rejected(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, lint = build_named_variant_inputs(root, island)
    with pytest.raises(ValueError, match="distinct named KiCad variants"):
        compare_board_variants(root, "controller", findings, "STANDARD", "standard")
    with pytest.raises(ValueError, match="No complete native population evidence"):
        compare_board_variants(root, "controller", findings, "STANDARD", "UNKNOWN")
    (lint.parent / "alt.board-fitted.csv").write_text("Ref,Val\nR1,1k\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Named variant evidence changed"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT")


def test_changed_project_source_invalidates_both_variant_sides(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island)
    board = island / "kicad/controller.kicad_pcb"
    board.write_bytes(board.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="current findings view"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT")


def test_native_summary_must_match_captured_toolchain_catalog(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island)
    replace_native_summary_catalog_digest(root, findings)

    with pytest.raises(ValueError, match="toolchain-catalog source differs"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT")


def test_variant_mutation_during_render_leaves_no_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, lint = build_named_variant_inputs(root, island)
    target = Path("build/board-variant-comparison/late-mutation")
    render = board_variant_compare.render_board_variant_comparison

    def mutate_variant_after_render(report: BoardVariantComparisonReport) -> str:
        page = render(report)
        (lint.parent / "alt.board-fitted.csv").write_text("Ref,Val\nR1,1k\n", encoding="utf-8")
        return page

    monkeypatch.setattr(
        board_variant_compare,
        "render_board_variant_comparison",
        mutate_variant_after_render,
    )
    with pytest.raises(ValueError, match="Named variant evidence changed"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT", target)

    assert not (root / target).exists()
    parent = root / target.parent
    assert not any(path.name.startswith(".late-mutation.") for path in parent.iterdir())


def test_staged_page_tampering_leaves_no_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    _, findings, _ = build_named_variant_inputs(root, island)
    target = Path("build/board-variant-comparison/late-page-tampering")
    serialize = board_variant_compare.model_json_bytes
    calls = 0

    def tamper_after_page_write(report: BoardVariantComparisonReport) -> bytes:
        nonlocal calls
        calls += 1
        if calls == 1:
            stage = next((root / target.parent).glob(".late-page-tampering.*"))
            (stage / "index.html").write_bytes(b"changed staged page")
        return serialize(report)

    monkeypatch.setattr(board_variant_compare, "model_json_bytes", tamper_after_page_write)
    with pytest.raises(ValueError, match="staged page differs from the captured report"):
        compare_board_variants(root, "controller", findings, "STANDARD", "ALT", target)

    assert not (root / target).exists()
    parent = root / target.parent
    assert not any(path.name.startswith(".late-page-tampering.") for path in parent.iterdir())


class _BoardVariantParity(McpParityHarness):
    async def _case_cli_mcp(self) -> None:
        _, findings, _ = build_named_variant_inputs(self.root, self.island)
        cli = await self.cli(
            "kicad_tooling.board_variant_compare",
            BoardVariantComparisonReport,
            "--project",
            "controller",
            "--findings-view",
            str(findings),
            "--before-variant",
            "STANDARD",
            "--after-variant",
            "ALT",
            "--output",
            "build/board-variant-comparison/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "findings_view": findings.relative_to(self.root).as_posix(),
            "before_variant": "STANDARD",
            "after_variant": "ALT",
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "compare_board_variants", BoardVariantComparisonReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_board_variant_comparison_parity() -> None:
    run_mcp_parity(_BoardVariantParity, "_case_cli_mcp")
