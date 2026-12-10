"""Keep source and artifact hash contracts typed in published reports."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    connectivity_atlas_models,
    design_lint_reconciliation_models,
    design_lint_report_models,
    power_tree_view_models,
    review_handoff_models,
    schematic_geometry_source,
    verification_timeline_models,
)
from kicad_tooling.hwrepo.source_state_models import (
    PathDigestInventory,
    SerializedPathDigestInventory,
    SourceHashInventory,
)

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]
_ROOT = Path(__file__).parents[1]


def test_design_lint_report_routes_use_the_shared_serialized_hash_contract() -> None:
    report_fields = get_type_hints(design_lint_report_models.DesignLintReport, include_extras=True)
    reconciliation_fields = get_type_hints(
        design_lint_reconciliation_models.DesignLintReconciliationReport,
        include_extras=True,
    )
    assert report_fields["source_hashes"] == SerializedPathDigestInventory
    assert reconciliation_fields["baseline_source_hashes"] == SerializedPathDigestInventory
    assert reconciliation_fields["current_source_hashes"] == SerializedPathDigestInventory


def test_whole_design_view_routes_use_the_shared_serialized_hash_contract() -> None:
    atlas_fields = get_type_hints(
        connectivity_atlas_models.ConnectivityAtlasReport, include_extras=True
    )
    power_tree_fields = get_type_hints(
        power_tree_view_models.PowerTreeViewReport, include_extras=True
    )
    assert atlas_fields["source_hashes"] == SerializedPathDigestInventory
    assert atlas_fields["artifacts_sha256"] == SerializedPathDigestInventory
    assert power_tree_fields["analysis_source_sha256"] == SerializedPathDigestInventory
    assert power_tree_fields["artifacts_sha256"] == SerializedPathDigestInventory


def test_history_handoff_and_timeline_use_the_shared_artifact_hash_contract() -> None:
    handoff_fields = get_type_hints(review_handoff_models.ReviewHandoffReport, include_extras=True)
    timeline_fields = get_type_hints(
        verification_timeline_models.VerificationTimelineReport, include_extras=True
    )
    assert handoff_fields["artifacts_sha256"] == SerializedPathDigestInventory
    assert timeline_fields["artifacts_sha256"] == SerializedPathDigestInventory


def test_source_and_artifact_hash_indexes_share_the_canonical_freezer() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    atlas_path = package / "connectivity_atlas_models.py"
    atlas_tree = ast.parse(atlas_path.read_text(encoding="utf-8"), filename=atlas_path.as_posix())
    atlas = next(
        node
        for node in atlas_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ConnectivityAtlasReport"
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "source_state_models"
        and any(alias.name == "freeze_source_artifact_hash_indexes" for alias in node.names)
        for node in atlas_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "freeze_source_artifact_hash_indexes"
        for method in atlas.body
        if isinstance(method, ast.FunctionDef)
        for node in ast.walk(method)
    )

    receipt_path = package / "verification_receipts.py"
    receipt_tree = ast.parse(
        receipt_path.read_text(encoding="utf-8"), filename=receipt_path.as_posix()
    )
    receipt = next(
        node
        for node in receipt_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "_VerificationOutputManifestBase"
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "source_state_models"
        and any(alias.name == "freeze_path_digest_inventory" for alias in node.names)
        for node in receipt_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "freeze_path_digest_inventory"
        for method in receipt.body
        if isinstance(method, ast.FunctionDef)
        for node in ast.walk(method)
    )


def test_source_bound_lint_report_inventories_are_immutable_and_keep_json_objects() -> None:
    from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
        DesignLintReconciliationReport,
    )
    from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

    baseline: SourceHashInventory = {"projects/board/main.kicad_sch": "a" * 64}
    current: SourceHashInventory = {"projects/board/main.kicad_sch": "a" * 64}
    lint = DesignLintReport(status="BLOCKED", project_id="board", source_hashes=baseline)
    reconciliation = DesignLintReconciliationReport(
        status="UNCHANGED",
        baseline_project_id="board",
        current_project_id="board",
        baseline_report_sha256="b" * 64,
        current_report_sha256="c" * 64,
        baseline_status="PASS",
        current_status="PASS",
        baseline_source_hashes=baseline,
        current_source_hashes=current,
    )

    baseline.clear()
    current.clear()
    expected = {"projects/board/main.kicad_sch": "a" * 64}
    assert lint.source_hashes == expected
    assert reconciliation.baseline_source_hashes == expected
    assert reconciliation.current_source_hashes == expected
    assert lint.model_dump(mode="json")["source_hashes"] == expected
    assert reconciliation.model_dump(mode="json")["baseline_source_hashes"] == expected
    with pytest.raises(TypeError):
        lint.source_hashes["projects/board/child.kicad_sch"] = "d" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        reconciliation.current_source_hashes["projects/board/child.kicad_sch"] = "d" * 64  # type: ignore[index]


def test_whole_design_view_inventories_are_immutable_and_keep_json_objects() -> None:
    from kicad_tooling.hwrepo.connectivity_atlas_models import ConnectivityAtlasReport
    from kicad_tooling.hwrepo.power_tree_view_models import PowerTreeViewReport

    atlas_sources: SourceHashInventory = {"projects/board/main.kicad_sch": "a" * 64}
    atlas_artifacts: PathDigestInventory = {"index.html": "b" * 64}
    atlas = ConnectivityAtlasReport(
        project_id="board",
        source_commit="c" * 40,
        toolchain_id="kicad-10",
        kicad_version="10.0.5",
        native_summary="build/native/summary.json",
        native_summary_sha256="d" * 64,
        netlist_sha256="e" * 64,
        netlist_command_sha256="f" * 64,
        native_summary_status="FAIL",
        native_netlist_check_status="FAIL",
        source_hashes=atlas_sources,
        components=(),
        pins=(),
        output_directory="build/connectivity-atlas",
        artifacts_sha256=atlas_artifacts,
    )
    power_sources: SourceHashInventory = {"projects/board/tests/electrical.json": "1" * 64}
    power_artifacts: PathDigestInventory = {"index.html": "2" * 64}
    power_tree = PowerTreeViewReport(
        project_id="board",
        rail_id="main",
        net="VIN",
        basis="authored rail map",
        analysis_status="PASS",
        source_receipt="build/electrical/report.json",
        source_report_sha256="3" * 64,
        requirements_sha256="4" * 64,
        analysis_source_sha256=power_sources,
        observation_status="RETAINED",
        source_status="CURRENT",
        source_groups=(),
        loads=(),
        undeclared_pins=(),
        output_directory="build/power-tree-view",
        artifacts_sha256=power_artifacts,
    )

    atlas_sources.clear()
    atlas_artifacts.clear()
    power_sources.clear()
    power_artifacts.clear()
    expected_atlas_sources = {"projects/board/main.kicad_sch": "a" * 64}
    expected_power_sources = {"projects/board/tests/electrical.json": "1" * 64}
    expected_artifact_hashes = {"index.html": "b" * 64}
    assert atlas.source_hashes == expected_atlas_sources
    assert power_tree.analysis_source_sha256 == expected_power_sources
    assert atlas.model_dump(mode="json")["source_hashes"] == expected_atlas_sources
    assert atlas.model_dump(mode="json")["artifacts_sha256"] == expected_artifact_hashes
    assert power_tree.model_dump(mode="json")["analysis_source_sha256"] == expected_power_sources
    assert power_tree.model_dump(mode="json")["artifacts_sha256"] == {"index.html": "2" * 64}
    assert ConnectivityAtlasReport.model_validate_json(atlas.model_dump_json()) == atlas
    assert PowerTreeViewReport.model_validate_json(power_tree.model_dump_json()) == power_tree
    with pytest.raises(TypeError):
        atlas.source_hashes["projects/board/child.kicad_sch"] = "5" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        atlas.artifacts_sha256["other.html"] = "6" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        power_tree.analysis_source_sha256["projects/board/child.kicad_sch"] = "7" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        power_tree.artifacts_sha256["other.html"] = "8" * 64  # type: ignore[index]


def test_schematic_source_tree_fingerprint_is_order_independent() -> None:
    first: SourceHashInventory = {
        "projects/controller/main.kicad_sch": "a" * 64,
        "projects/controller/child.kicad_sch": "b" * 64,
    }
    second: SourceHashInventory = dict(reversed(tuple(first.items())))

    assert schematic_geometry_source.source_tree_sha256(first) == (
        schematic_geometry_source.source_tree_sha256(second)
    )
