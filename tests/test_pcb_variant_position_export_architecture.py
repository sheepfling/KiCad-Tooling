"""Ownership boundaries for named-variant PCB position exports."""

from __future__ import annotations

import ast
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbVariantPopulationEvidence,
    PcbVariantPositionArtifact,
)
from kicad_tooling.hwrepo.pcb_variant_position_export import (
    position_exports_match,
    read_pcb_variant_position_export,
)

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]

ROOT = Path(__file__).resolve().parents[1]
HWREPO = ROOT / "kicad_tooling" / "hwrepo"


def _import_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        f"{'.' * node.level}{node.module or ''}"
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }


def test_position_export_has_one_owner_used_by_capture_and_revalidation() -> None:
    owner = HWREPO / "pcb_variant_position_export.py"
    freshness_owner = HWREPO / "pcb_variant_capture_freshness.py"
    capture_owner = HWREPO / "pcb_variant_population_capture.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert ".pcb_variant_position_export" in _import_modules(freshness_owner)
    assert ".pcb_variant_capture_freshness" in _import_modules(capture_owner)
    capture = ast.parse(capture_owner.read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(capture) if isinstance(node, ast.Call)]
    freshness_check_line = next(
        node.lineno
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "verify_variant_capture_outputs"
    )
    complete_coverage_line = next(
        node.lineno
        for node in calls
        if isinstance(node.func, ast.Name)
        and node.func.id == "PcbVariantPopulationCoverage"
        and any(
            keyword.arg == "status"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value == "COMPLETE"
            for keyword in node.keywords
        )
    )
    assert freshness_check_line < complete_coverage_line
    assert ".pcb_variant_position_export" in _import_modules(HWREPO / "cross_probe_variant.py")
    assert ".pcb_variant_population_capture" not in _import_modules(
        HWREPO / "cross_probe_variant.py"
    )


def test_position_export_freshness_rejects_changed_bytes(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    path = root / "variant.csv"
    content = b"Reference,Value\nU1,probe\n"
    path.write_bytes(content)
    parsed = read_pcb_variant_position_export(path)
    artifact = PcbVariantPositionArtifact(path="variant.csv", sha256=parsed.source_sha256)

    assert artifact.sha256 == sha256(content).hexdigest()
    assert position_exports_match(root, (artifact,))

    path.write_bytes(content + b"R1,changed\n")
    assert not position_exports_match(root, (artifact,))


def test_variant_position_artifact_projection_preserves_coverage_wire_shape() -> None:
    evidence = PcbVariantPopulationEvidence(
        variant="Assembly A",
        netlist_path="build/netlist.xml",
        netlist_sha256="a" * 64,
        netlist_command_path="build/netlist.command.json",
        netlist_command_sha256="b" * 64,
        board_all_positions_path="build/all.csv",
        board_all_positions_sha256="c" * 64,
        board_all_command_path="build/all.command.json",
        board_all_command_sha256="d" * 64,
        board_fitted_positions_path="build/fitted.csv",
        board_fitted_positions_sha256="e" * 64,
        board_fitted_command_path="build/fitted.command.json",
        board_fitted_command_sha256="f" * 64,
    )

    assert evidence.position_export_artifacts == (
        PcbVariantPositionArtifact(path="build/all.csv", sha256="c" * 64),
        PcbVariantPositionArtifact(path="build/fitted.csv", sha256="e" * 64),
    )
    assert "position_export_artifacts" not in evidence.model_dump()
