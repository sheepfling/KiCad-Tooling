"""Keep chart receipt contracts owned by their focused electrical module."""

from __future__ import annotations

import ast
from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import electrical_chart_models, models
from kicad_tooling.hwrepo.electrical_chart_models import (
    AcComparisonReport,
    AcComparisonRun,
    ElectricalChartsReport,
)
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

MODEL_NAMES = (
    "ElectricalChartCase",
    "ElectricalChartsReport",
    "ElectricalChartsSuiteReport",
)


def test_chart_models_have_bounded_owner_and_compatible_exports() -> None:
    owner = REPO_ROOT / "kicad_tooling/hwrepo/electrical_chart_models.py"
    registry = REPO_ROOT / "kicad_tooling/hwrepo/models.py"
    owner_classes = {
        node.name for node in ast.parse(owner.read_text()).body if isinstance(node, ast.ClassDef)
    }
    registry_classes = {
        node.name for node in ast.parse(registry.read_text()).body if isinstance(node, ast.ClassDef)
    }
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert set(MODEL_NAMES) <= owner_classes
    assert "ElectricalChartSourceRequirements" in owner_classes
    assert not (set(MODEL_NAMES) & registry_classes)
    assert "ElectricalChartSourceRequirements" not in registry_classes
    for name in MODEL_NAMES:
        model = getattr(electrical_chart_models, name)
        assert getattr(models, name) is model
        assert model.__module__ == "kicad_tooling.hwrepo.electrical_chart_models"
    assert (
        electrical_chart_models.ElectricalChartSourceRequirements.__module__
        == "kicad_tooling.hwrepo.electrical_chart_models"
    )


def test_production_consumers_import_chart_models_from_owner() -> None:
    package = REPO_ROOT / "kicad_tooling"
    for path in sorted(package.rglob("*.py")):
        if path.name in {"models.py", "electrical_chart_models.py"}:
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if node.module == "models" or node.module.endswith(".models"):
                assert not ({item.name for item in node.names} & set(MODEL_NAMES)), path
    for relative in (
        "hwrepo/electrical_charts.py",
        "hwrepo/mcp_new_workflows.py",
        "hwrepo/mcp_electrical_tools.py",
        "hwrepo/review_overview_simulation_receipt.py",
        "electrical_charts.py",
    ):
        path: Path = package / relative
        imported = {
            item.name
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("electrical_chart_models")
            for item in node.names
        }
        assert imported & set(MODEL_NAMES), path


def test_chart_and_comparison_digest_maps_are_immutable_json_inventories() -> None:
    expected_type = SerializedPathDigestInventory
    assert (
        get_type_hints(ElectricalChartsReport, include_extras=True)["artifacts_sha256"]
        is expected_type
    )
    assert get_type_hints(AcComparisonRun, include_extras=True)["input_sha256"] is expected_type
    assert (
        get_type_hints(AcComparisonReport, include_extras=True)["artifacts_sha256"] is expected_type
    )

    chart_hashes = {"index.html": "a" * 64}
    chart_report = ElectricalChartsReport(
        project_id="controller",
        status="PASS",
        source_analysis_status="PASS",
        source_receipt="build/electrical/run/electrical.json",
        source_report_sha256="b" * 64,
        run_directory="build/electrical-charts/run",
        cases=(),
        artifacts_sha256=chart_hashes,
    )
    chart_hashes.clear()
    assert isinstance(chart_report.artifacts_sha256, MappingProxyType)
    assert dict(chart_report.artifacts_sha256) == {"index.html": "a" * 64}

    input_hashes = {"projects/controller/controller.kicad_sch": "c" * 64}
    comparison_run = AcComparisonRun(
        receipt="build/electrical/run/electrical.json",
        report_sha256="d" * 64,
        requirements_sha256="e" * 64,
        waveform_sha256="f" * 64,
        analysis_status="PASS",
        input_sha256=input_hashes,
        samples=2,
        first_hz=1.0,
        last_hz=2.0,
        window_start_hz=1.0,
        window_stop_hz=2.0,
    )
    input_hashes.clear()
    assert isinstance(comparison_run.input_sha256, MappingProxyType)
    assert dict(comparison_run.input_sha256) == {
        "projects/controller/controller.kicad_sch": "c" * 64
    }

    comparison_hashes = {"index.html": "1" * 64}
    comparison = AcComparisonReport(
        project_id="controller",
        case_id="passband",
        measure_id="gain",
        expression="db(v(out)/v(in))",
        unit="dB",
        quantity_kind="SCALAR",
        baseline=comparison_run,
        candidate=comparison_run,
        overlap="OVERLAP",
        display_points_baseline=2,
        display_points_candidate=2,
        output_directory="build/electrical-ac-comparison/run",
        artifacts_sha256=comparison_hashes,
    )
    comparison_hashes.clear()
    assert isinstance(comparison.artifacts_sha256, MappingProxyType)
    assert dict(comparison.artifacts_sha256) == {"index.html": "1" * 64}
    serialized = comparison.model_dump(mode="json")
    assert serialized["baseline"]["input_sha256"] == {
        "projects/controller/controller.kicad_sch": "c" * 64
    }
    assert serialized["artifacts_sha256"] == {"index.html": "1" * 64}
    assert AcComparisonReport.model_validate_json(comparison.model_dump_json()) == comparison
